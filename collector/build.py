"""Calcule dashboard.json (variations sur 24 h) à partir de la base SQLite.

Usage : python collector/build.py [--db data/ah.sqlite] [--out site/dashboard.json]
"""
from __future__ import annotations

import argparse
import datetime
import re
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from categories import CATEGORIES, category_for  # noqa: E402
import store  # noqa: E402

DAY = 24 * 3600
MIN_LISTINGS = 5              # liquidité minimale pour compter un objet
MIN_QUANTITY = 10             # unités en vente minimales aux deux relevés
MIN_PRICE = 100               # prix de référence minimal (1 pa) : en dessous, les % n'ont pas de sens
FLAT = 0.01                   # sous 1 %, un objet est considéré stable
TOP_N = 10


def load_overrides(path: str) -> dict[int, dict]:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {int(k): v for k, v in json.load(f).items() if not k.startswith("_")}


PERIODS = [("6h", 6), ("12h", 12), ("24h", 24), ("3j", 72), ("7j", 168)]
BLOCKS_N = 250


SELL_RATIO = 1.25        # prix actuel au moins 25 % au-dessus de la valeur de marché TSM
BUY_RATIO = 0.75         # annonces au plus à 75 % de la valeur de référence
AH_CUT = 0.05            # commission de l'hôtel des ventes
MIN_SOLD_PER_DAY = 5     # ventes par jour dans la région (TSM)
MIN_SALE_RATE = 0.2      # part des annonces qui finissent vendues (TSM)


KEEP_CATEGORIES = {"cuir": "Travail du cuir", "tissu": "Couture"}   # Greg garde cuirs et tissus pour ses persos secondaires
# Produits des recharges (Mooncloth, Cured Rugged Hide, Refined Deeprock Salt) : faits pour être vendus.
KEEP_EXCEPT = {14342, 15407, 15409}


def build_advice(db, house: int, snap_now: int, ref_item, meta: dict | None = None,
                 events: list | None = None) -> tuple[dict, dict]:
    """Que vendre / Qu'acheter, à partir des moyennes publiques de TSM et du dernier relevé.

    Renvoie aussi un verdict par objet ({id: (action, limite, raison)}), le même que celui de
    l'onglet Conseils, repris ligne à ligne dans l'onglet Expert. Priorité : plan d'événement,
    puis les règles « Que vendre » / « Qu'acheter », puis garder / attendre selon le prix habituel."""
    meta = meta or {}
    verdicts: dict[int, tuple] = {}
    # Plans d'événement (calendrier de raid) : plus précis que la règle générale, ils passent devant.
    for ev in events or []:
        for g in ev["groups"]:
            for it in g["items"]:
                verdicts.setdefault(it["id"], (it["action"], it["limit"], it["why"]))

    def keep(item_id):
        """Cuir et tissu : jamais « vendre » ni « attendre », Greg les garde pour ses persos secondaires."""
        cat = meta.get(item_id, {}).get("category")
        v = verdicts.get(item_id)
        if cat in KEEP_CATEGORIES and item_id not in KEEP_EXCEPT and v and v[0] != "acheter":
            verdicts[item_id] = ("garder", None, f"Gardé pour monter {KEEP_CATEGORIES[cat]} sur tes persos secondaires.")

    try:
        realm = {r[0]: r[1:] for r in db.execute(
            "SELECT item_id, market, historical, updated_at FROM tsm_realm")}
        region = {r[0]: r[1:] for r in db.execute(
            "SELECT item_id, avg_sale, sale_rate, sold_per_day, updated_at FROM tsm_region")}
    except Exception:
        realm = region = {}
    if not realm or not region:
        for i in list(verdicts):
            keep(i)
        return {"available": False}, verdicts

    # Seulement consommables, munitions et composants : l'équipement a des variantes (« de l'ours »,
    # « des éléments »...) qui partagent un numéro d'objet, leurs prix ne se comparent pas.
    tradable = {r[0] for r in db.execute("SELECT item_id FROM items WHERE class_id IN (0, 6, 7)")}
    current = {r[0]: r[1:] for r in db.execute(
        "SELECT item_id, min_unit, quantity FROM item_stats WHERE snapshot_id = ?", (snap_now,))
        if r[0] in tradable}

    sell, base = [], {}
    for item_id, (min_unit, qty) in current.items():
        if item_id not in realm or item_id not in region:
            continue
        market, historical, _ = realm[item_id]
        avg_sale, rate, spd, _ = region[item_id]
        ref = max(market or 0, historical or 0)
        if not ref or (spd or 0) < MIN_SOLD_PER_DAY:
            continue                                             # trop peu de ventes : pas de verdict
        ratio = min_unit / ref
        if ratio >= SELL_RATIO and (rate or 0) >= MIN_SALE_RATE:
            sell.append(((ratio - 1) * ref * min(spd, 200), item_id, min_unit, ref, ratio - 1))
            base[item_id] = ("vendre", ref, f"+{round((ratio - 1) * 100)} % au-dessus de l'habitude : vends maintenant, pas sous la limite.")
        elif ratio < 1:
            base[item_id] = ("garder", ref, "Sous le prix habituel : si tu en as, garde-les et vends quand le prix revient à la limite.")
        else:
            resale = min(market or ref, historical or ref, avg_sale or market or ref)   # même limite que « Qu'acheter »
            base[item_id] = ("attendre", int(resale * BUY_RATIO),
                             "Cher, mais trop peu d'annonces finissent vendues pour conseiller de vendre : attends."
                             if ratio >= SELL_RATIO else
                             "Prix normal, ni bonne affaire ni pic : attends une annonce sous la limite pour acheter.")
    sell.sort(reverse=True)

    listings: dict[int, list[tuple[int, int]]] = {}
    for item_id, qty, unit in db.execute(
            "SELECT item_id, quantity, unit_price FROM last_listings WHERE house_id = ?", (house,)):
        listings.setdefault(item_id, []).append((unit, qty))
    buy = []
    for item_id, lots in listings.items():
        if item_id not in tradable or item_id not in realm or item_id not in region:
            continue
        market, historical, _ = realm[item_id]
        avg_sale, rate, spd, _ = region[item_id]
        if not market or not historical or (spd or 0) < MIN_SOLD_PER_DAY or (rate or 0) < 0.3:
            continue
        resale = min(market, historical, avg_sale or market)     # prix de revente prudent
        limit = int(resale * BUY_RATIO)
        cap = max(1, int(spd / 5))                               # ne pas acheter plus que ce qui s'écoule
        lots.sort()
        qty = cost = 0
        for unit, q in lots:
            if unit > limit or qty >= cap:
                break
            take = min(q, cap - qty)
            qty += take
            cost += take * unit
        if not qty:
            continue
        margin = int(resale * (1 - AH_CUT)) * qty - cost
        if margin < 10000:                                       # moins de 1 po de marge : ignoré
            continue
        buy.append((margin, item_id, qty, limit, int(resale), cost))
        base[item_id] = ("acheter", limit, f"Annonces sous le prix habituel : achètes-en {qty} au plus à la limite, "
                                           f"revends vers le prix habituel (marge estimée {margin // 10000} po).")
    buy.sort(reverse=True)

    for item_id, v in base.items():
        verdicts.setdefault(item_id, v)
    for item_id in list(verdicts):
        keep(item_id)
    # Les listes ne gardent que les objets dont le verdict final est le même : les deux onglets concordent.
    sell = [x for x in sell if verdicts[x[1]][0] == "vendre"]
    buy = [x for x in buy if verdicts[x[1]][0] == "acheter"]

    any_realm = next(iter(realm.values()))
    return {
        "available": True,
        "tsm_realm_at": any_realm[2],
        "tsm_region_at": next(iter(region.values()))[3],
        "sell": [ref_item(i, price=p, floor=f, above=round(a, 3)) for _, i, p, f, a in sell[:12]],
        "buy": [ref_item(i, quantity=q, max_price=l, resale=r, cost=c, margin=m)
                for m, i, q, l, r, c in buy[:30]],
    }, verdicts


BUY_MAX = 1.10          # on achète jusqu'à 10 % au-dessus du prix habituel
ALREADY_HIGH = 1.35     # au-delà, la hausse est déjà faite
SELL_FLOOR = 1.20       # pendant la fenêtre de vente, plancher = habituel + 20 %


def build_events(db, snap_now: int, t_now: int, ref_item, path: str) -> list:
    """Plans « acheter / garder / vendre » autour des événements du calendrier (data/events.json)."""
    try:
        with open(path, encoding="utf-8") as f:
            cal = json.load(f).get("events", [])
    except (OSError, ValueError):
        return []
    try:
        tsm = {r[0]: r[1:] for r in db.execute("SELECT item_id, market, historical FROM tsm_realm")}
        reg = {r[0]: r[1:] for r in db.execute("SELECT item_id, sold_per_day, sale_rate FROM tsm_region")}
    except Exception:
        tsm, reg = {}, {}
    now = {r[0]: r[1:] for r in db.execute(
        "SELECT item_id, market_unit, min_unit, quantity FROM item_stats WHERE snapshot_id = ?", (snap_now,))}
    out = []
    for ev in cal:
        at = int(datetime.datetime.fromisoformat(ev["at"].replace("Z", "+00:00")).timestamp())
        buy_end = at - int(ev.get("buy_until_days", 1) * 86400)
        sell_end = at + int(ev.get("sell_for_days", 12) * 86400)
        if t_now > sell_end + 7 * 86400:
            continue
        phase = ("acheter" if t_now < buy_end else "garder" if t_now < at
                 else "vendre" if t_now < sell_end else "après")
        groups = []
        for g in ev.get("groups", []):
            rows = []
            for item_id in g["items"]:
                cur = now.get(item_id)
                t = tsm.get(item_id)
                habit = (t[0] or t[1]) if t else None   # valeur de marché TSM (~14 j) : le jeu est jeune, 60 j serait trompeur
                if not cur or not habit:
                    continue
                price = cur[0] or cur[1]
                gap = price / habit - 1
                spd, rate = reg.get(item_id, (None, None))
                conf = g.get("confidence", "guessing")
                liquid = (spd or 0) >= 10
                if not liquid:
                    conf = "guessing"
                if phase == "acheter":
                    if gap <= BUY_MAX - 1:
                        action, limit = "acheter", habit * BUY_MAX
                        why = "Au prix habituel : achète sous la limite et garde jusqu'à l'ouverture."
                    elif price <= habit * ALREADY_HIGH:
                        action, limit = "attendre", habit * BUY_MAX
                        why = "Déjà au-dessus de l'habitude : n'achète que si une annonce passe sous la limite."
                    else:
                        action, limit = "vendre", habit * ALREADY_HIGH
                        why = "La hausse est déjà faite avant l'ouverture : vends ton stock au-dessus de la limite, n'en achète pas."
                elif phase == "garder":
                    action, limit = "garder", habit * 1.5
                    why = "Dernier jour avant l'ouverture : garde ton stock, sauf si quelqu'un paie au-dessus de la limite."
                elif phase == "vendre":
                    action, limit = "vendre", habit * SELL_FLOOR
                    why = "Fenêtre de vente : poste en soirée de raid, par petits lots, jamais sous la limite."
                else:
                    action, limit = "vendre", habit
                    why = "Fin de l'effet d'ouverture : écoule le reste, pas sous le prix habituel."
                if not liquid:
                    why += " Peu de ventes par jour : risque de rester avec le stock."
                rows.append(ref_item(item_id, price=round(price), habit=round(habit), gap=round(gap, 3),
                                     action=action, limit=round(limit), confidence=conf,
                                     sold_per_day=round(spd, 1) if spd else None, why=why))
            if rows:
                groups.append({"label": g["label"], "why": g.get("why", ""),
                               "confidence": g.get("confidence", "guessing"), "items": rows})
        out.append({"key": ev.get("key"), "title": ev["title"], "at": at, "buy_end": buy_end,
                    "sell_end": sell_end, "phase": phase, "source": ev.get("source"),
                    "source_label": ev.get("source_label"), "groups": groups})
    return out


def build_consumables(db, snap_now: int, path: str) -> dict:
    """Consommables de raid par spé (data/consumables.json), avec prix du dernier relevé et repères TSM."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    ids = [int(k) for k in data.get("items", {})]
    # Juju liés quand ramassés : on suit l'E'ko qui les donne chez Witch Doctor Mau'ari.
    ids += [it["via"]["id"] for it in data.get("items", {}).values() if it.get("via")]
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    now = {r[0]: r[1:] for r in db.execute(
        f"SELECT item_id, market_unit, min_unit, quantity FROM item_stats WHERE snapshot_id = ? AND item_id IN ({marks})",
        (snap_now, *ids))}
    meta = {r[0]: r[1:] for r in db.execute(
        f"SELECT item_id, name, icon, quality FROM items WHERE item_id IN ({marks}) AND found = 1", ids)}
    try:
        tsm = {r[0]: r[1] for r in db.execute(f"SELECT item_id, market FROM tsm_realm WHERE item_id IN ({marks})", ids)}
        reg = {r[0]: r[1] for r in db.execute(f"SELECT item_id, sold_per_day FROM tsm_region WHERE item_id IN ({marks})", ids)}
    except Exception:
        tsm, reg = {}, {}
    def market(i):
        cur = now.get(i)
        return {"price": (cur[0] or cur[1]) if cur else None, "qty": cur[2] if cur else 0,
                "habit": tsm.get(i), "spd": round(reg[i], 1) if reg.get(i) else None}

    items = {}
    for k, it in data["items"].items():
        i = int(k)
        cur, m = now.get(i), meta.get(i)
        if it.get("via"):
            # Prix d'un Juju = prix des E'ko qu'il coûte (per E'ko par Juju).
            v = it["via"]
            em, per = market(v["id"]), v.get("per", 1)
            items[k] = {**it, "icon": f"https://wow.zamimg.com/images/wow/icons/medium/{it['icon']}.jpg",
                        "via": {**v, **em, "icon": "https://wow.zamimg.com/images/wow/icons/medium/inv_stone_01.jpg"},
                        "price": em["price"] * per if em["price"] else None, "qty": em["qty"] // per,
                        "habit": em["habit"] * per if em["habit"] else None, "spd": em["spd"], "forever": False}
            continue
        items[k] = {
            **it,
            "name": it["name"],               # nom anglais du catalogue (Wowhead Forever), comme le reste du site
            "icon": (m[1] if m and m[1] else f"https://wow.zamimg.com/images/wow/icons/medium/{it['icon']}.jpg"),
            "q": (m[2] if m and m[2] else it.get("q")),
            "price": (cur[0] or cur[1]) if cur else None,
            "qty": cur[2] if cur else 0,
            "habit": tsm.get(i),
            "spd": round(reg[i], 1) if reg.get(i) else None,
            "forever": i >= 230000,          # numéros créés pour Forever (les objets d'origine sont sous 25 000)
        }
    return {"notes": data.get("notes", []), "categories": data.get("categories", []),
            "items": items, "specs": data.get("specs", []), "everyone": data.get("everyone", [])}


GREG_PROFESSIONS = ("alchimie", "ingénierie")


def build_crafts(db, snap_now: int, path: str) -> dict:
    """Rentabilité de toutes les recettes (data/recipes.json) au prix de l'HV du dernier relevé.

    Coût d'un composant : le moins cher entre l'HV, le vendeur et sa propre fabrication."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    vendor = {int(k): v for k, v in data.get("vendor_prices", {}).items()}
    profs = {k: v for k, v in data.items() if isinstance(v, list)}
    hv = {r[0]: r[1:] for r in db.execute(
        "SELECT item_id, market_unit, quantity FROM item_stats WHERE snapshot_id = ?", (snap_now,))}
    try:
        spd = {r[0]: r[1] for r in db.execute("SELECT item_id, sold_per_day FROM tsm_region")}
    except Exception:
        spd = {}
    names = {r[0]: r[1] for r in db.execute("SELECT item_id, name FROM items")}
    icons = {r[0]: r[1] for r in db.execute("SELECT item_id, icon FROM items")}
    quals = {r[0]: r[1] for r in db.execute("SELECT item_id, quality FROM items")}
    by_product: dict[int, list] = {}
    for recs in profs.values():
        for r in recs:
            by_product.setdefault(r["product"], []).append(r)

    memo: dict[int, tuple] = {}

    def unit_cost(item_id: int, depth: int = 0):
        """(coût en cuivre, source) ou (None, None)."""
        if item_id in memo:
            return memo[item_id]
        best = (None, None)
        if item_id in vendor:
            best = (vendor[item_id], "vendeur")
        if item_id in hv and hv[item_id][0] and (best[0] is None or hv[item_id][0] < best[0]):
            best = (hv[item_id][0], "HV")
        if depth < 3:
            memo[item_id] = best      # évite les boucles (transmutations)
            for r in by_product.get(item_id, []):
                if r.get("cooldown_h"):
                    continue          # une transmutation ne sert pas de fournisseur : recharge limitée
                c = recipe_cost(r, depth + 1)
                if c is not None:
                    c /= r.get("yield", 1)
                    if best[0] is None or c < best[0]:
                        best = (c, "fabriqué")
        memo[item_id] = best
        return best

    def recipe_cost(r, depth=0):
        total = 0
        for i, q in r["reagents"]:
            c, _ = unit_cost(i, depth)
            if c is None:
                return None
            total += c * q
        return total

    out = {}
    used = set()
    for prof, recs in profs.items():
        rows = []
        for r in recs:
            prod = r["product"]
            if prod not in hv:
                continue
            cost = recipe_cost(r)
            if cost is None:
                continue
            y = r.get("yield", 1)
            sell = hv[prod][0] * y
            net = sell * (1 - AH_CUT)
            regs = []
            for i, q in r["reagents"]:
                c, src = unit_cost(i)
                regs.append([i, q, round(c), src])
                used.add(i)
            used.add(prod)
            rows.append({"id": prod, "skill": r.get("skill"), "yield": y, "cost": round(cost), "sell": round(sell),
                         "profit": round(net - cost), "margin": round((net - cost) / cost, 3) if cost else None,
                         "sold_per_day": round(spd[prod], 1) if spd.get(prod) else None,
                         "on_sale": hv[prod][1], "cooldown_h": r.get("cooldown_h"),
                         "rare": (r.get("quality") or 0) >= 3, "reagents": regs})
        rows.sort(key=lambda c: -c["profit"])
        out[prof] = rows
    order = [p for p in GREG_PROFESSIONS if p in out] + [p for p in out if p not in GREG_PROFESSIONS]
    return {"professions": order, "mine": list(GREG_PROFESSIONS), "crafts": out,
            "items": {str(i): [names.get(i) or f"Objet n° {i}", icons.get(i), quals.get(i)] for i in sorted(used)}}


CANDLE_HOURS = 4
DEPTH_LEVELS = 10         # prix les plus bas affichés dans la profondeur de marché
WALL_SCAN = 40            # niveaux examinés pour trouver le « mur »
WALL_MAX_RATIO = 3.0      # le mur doit rester à moins de 3 fois le prix le plus bas


def find_wall(levels: list[tuple[int, int]]):
    """Le « mur » : le palier de prix qui concentre le plus d'unités parmi les plus bas.

    Renvoie [prix, unités, unités moins chères, coût pour tout acheter sous le mur] ou None."""
    if len(levels) < 2:
        return None
    floor = levels[0][0]
    scan = [lv for lv in levels[:WALL_SCAN] if lv[0] <= floor * WALL_MAX_RATIO]
    k = max(range(len(scan)), key=lambda i: (scan[i][1], -i))
    below = scan[:k]
    return [scan[k][0], scan[k][1], sum(q for _, q in below), sum(p * q for p, q in below)]


def build_terminal(db, house: int, item_ids: list[int], out_dir: str) -> int:
    """Un petit fichier par objet pour l'onglet Terminal.

    c : bougies de 4 h, une ligne par tranche :
        [début, ouv., haut, bas, clôt. (prix unitaire le plus bas de chaque relevé),
         ouv., haut, bas, clôt. (prix médian), unités en vente, annonces, unités disparues, unités annoncées]
    depth : les DEPTH_LEVELS prix les plus bas du dernier relevé [prix, unités] ; wall : voir find_wall."""
    os.makedirs(out_dir, exist_ok=True)
    wanted = set(item_ids)
    step = CANDLE_HOURS * 3600
    series: dict[int, list] = {i: [] for i in wanted}
    for item_id, t, mn, med, qty, nl in db.execute(
            "SELECT st.item_id, s.taken_at, st.min_unit, st.median_unit, st.quantity, st.listings FROM item_stats st "
            "JOIN snapshots s ON s.id = st.snapshot_id WHERE s.house_id = ? ORDER BY s.taken_at", (house,)):
        if item_id in wanted:
            series[item_id].append((t, mn, med, qty, nl))

    def per_bucket(sql):
        out: dict[int, dict] = {i: {} for i in wanted}
        for item_id, t, q in db.execute(sql, (house,)):
            if item_id in wanted:
                b = t // step * step
                out[item_id][b] = out[item_id].get(b, 0) + q
        return out
    gone = per_bucket("SELECT g.item_id, s.taken_at, g.qty_gone FROM item_gone g "
                      "JOIN snapshots s ON s.id = g.snapshot_id WHERE s.house_id = ?")
    new = per_bucket("SELECT n.item_id, s.taken_at, n.qty_new FROM item_new n "
                     "JOIN snapshots s ON s.id = n.snapshot_id WHERE s.house_id = ?")
    depth: dict[int, dict] = {i: {} for i in wanted}
    for item_id, price, qty in db.execute(
            "SELECT item_id, unit_price, quantity FROM last_listings WHERE house_id = ?", (house,)):
        if item_id in wanted:
            depth[item_id][price] = depth[item_id].get(price, 0) + qty
    for old in os.listdir(out_dir):
        if old.endswith(".json"):
            os.remove(os.path.join(out_dir, old))
    for item_id in wanted:
        candles = []
        for t, mn, med, qty, nl in series[item_id]:
            b = t // step * step
            if candles and candles[-1][0] == b:
                c = candles[-1]
                c[2], c[3], c[4] = max(c[2], mn), min(c[3], mn), mn
                c[6], c[7], c[8] = max(c[6], med), min(c[7], med), med
                c[9], c[10] = qty, nl
            else:
                candles.append([b, mn, mn, mn, mn, med, med, med, med, qty, nl])
        for c in candles:
            c += [gone[item_id].get(c[0], 0), new[item_id].get(c[0], 0)]
        levels = sorted(depth[item_id].items())
        with open(os.path.join(out_dir, f"{item_id}.json"), "w", encoding="utf-8") as f:
            json.dump({"step": step, "c": candles, "depth": levels[:DEPTH_LEVELS], "wall": find_wall(levels),
                       "on_sale": sum(q for _, q in levels), "n_levels": len(levels)}, f, separators=(",", ":"))
    return len(wanted)


EXPERT_REFS = (("1h", 3600, 1800), ("24h", 24 * 3600, 3 * 3600), ("7j", 7 * 24 * 3600, 24 * 3600))
SPARK_POINTS = 28
ICON_BASE = "https://render.worldofwarcraft.com/"


def build_expert(db, house: int, snap_now: int, t_now: int, meta: dict, eligible, verdicts: dict | None = None) -> dict:
    """Table complète de l'onglet Expert : un objet par ligne, colonnes compactes."""
    def stats(snap_id):
        return {r[0]: r[1:] for r in db.execute(
            "SELECT item_id, min_unit, market_unit, quantity, listings FROM item_stats WHERE snapshot_id = ?",
            (snap_id,))}

    now = {i: v for i, v in stats(snap_now).items() if eligible(i)}
    refs = {}
    for key, ago, tol in EXPERT_REFS:
        target = t_now - ago
        r = db.execute("SELECT id, taken_at FROM snapshots WHERE house_id = ? AND taken_at BETWEEN ? AND ? "
                       "ORDER BY ABS(taken_at - ?) LIMIT 1", (house, target - tol, target + tol, target)).fetchone()
        refs[key] = (stats(r[0]), r[1]) if r else (None, None)

    # Courbe : jusqu'à SPARK_POINTS relevés répartis sur les 7 derniers jours.
    snaps = db.execute("SELECT id, taken_at FROM snapshots WHERE house_id = ? AND taken_at >= ? ORDER BY taken_at",
                       (house, t_now - 7 * 24 * 3600)).fetchall()
    if len(snaps) > SPARK_POINTS:
        step = (len(snaps) - 1) / (SPARK_POINTS - 1)
        snaps = [snaps[round(k * step)] for k in range(SPARK_POINTS)]
    spark_ids = [s[0] for s in snaps]
    spark: dict[int, list] = {i: [None] * len(spark_ids) for i in now}
    pos = {sid: k for k, sid in enumerate(spark_ids)}
    if spark_ids:
        q = ",".join("?" * len(spark_ids))
        for sid, item_id, price in db.execute(
                f"SELECT snapshot_id, item_id, market_unit FROM item_stats WHERE snapshot_id IN ({q})", spark_ids):
            if item_id in spark:
                spark[item_id][pos[sid]] = price

    gone = dict(((i, (c, q)) for i, c, q in db.execute(
        "SELECT g.item_id, SUM(g.copper_gone), SUM(g.qty_gone) FROM item_gone g JOIN snapshots s ON s.id = g.snapshot_id "
        "WHERE s.house_id = ? AND s.taken_at > ? GROUP BY g.item_id", (house, t_now - 24 * 3600))))
    try:
        tsm = {r[0]: r[1] for r in db.execute("SELECT item_id, market FROM tsm_realm")}
        spd = {r[0]: r[1] for r in db.execute("SELECT item_id, sold_per_day FROM tsm_region")}
    except Exception:
        tsm, spd = {}, {}

    def change(item_id, key):
        ref = refs[key][0]
        if ref is None:
            return None
        r = ref.get(item_id)
        cur = now[item_id]
        if not r or r[1] <= 0 or r[3] < 2 or cur[3] < 2:
            return None
        return round(cur[1] / r[1] - 1, 4)

    whys: list[str] = []                     # raisons des verdicts, partagées entre lignes (indice dans la ligne)
    why_ix: dict[str, int] = {}

    def verdict(item_id):
        v = (verdicts or {}).get(item_id)
        if not v:
            return None
        k = why_ix.setdefault(v[2], len(whys))
        if k == len(whys):
            whys.append(v[2])
        return [v[0], round(v[1]) if v[1] else None, k]

    rows = []
    for item_id, (min_unit, market, qty, listings) in now.items():
        m = meta.get(item_id, {})
        icon = m.get("icon") or ""
        g = gone.get(item_id, (0, 0))
        rows.append([item_id, m.get("name") or f"Objet n° {item_id}",
                     icon[len(ICON_BASE):] if icon.startswith(ICON_BASE) else icon,
                     m.get("category"), min_unit, market, qty, listings,
                     change(item_id, "1h"), change(item_id, "24h"), change(item_id, "7j"),
                     g[0] or 0, g[1] or 0, tsm.get(item_id), round(spd[item_id], 1) if spd.get(item_id) else None,
                     spark[item_id], m.get("quality"), verdict(item_id)])
    rows.sort(key=lambda r: -(r[11] or 0))
    return {
        "snapshot_at": t_now,
        "icon_base": ICON_BASE,
        "refs": {k: v[1] for k, v in refs.items()},
        "spark_at": [s[1] for s in snaps],
        "columns": ["id", "name", "icon", "category", "min", "market", "quantity", "listings",
                    "ch1h", "ch24h", "ch7j", "gone_copper_24h", "gone_qty_24h", "tsm_market", "tsm_sold_per_day", "spark", "quality", "verdict"],
        "verdict_why": whys,
        "categories": [[k, label] for k, label in CATEGORIES],
        "rows": rows,
    }


def build(db_path: str, house_id: int | None, overrides_path: str) -> dict:
    db = store.connect(db_path)
    q = "SELECT id, house_id, taken_at FROM snapshots"
    params: tuple = ()
    if house_id is not None:
        q += " WHERE house_id = ?"
        params = (house_id,)
    latest = db.execute(q + " ORDER BY taken_at DESC LIMIT 1", params).fetchone()
    if not latest:
        sys.exit("Aucun instantané en base.")
    snap_now, house, t_now = latest
    oldest = db.execute("SELECT id, taken_at FROM snapshots WHERE house_id = ? ORDER BY taken_at LIMIT 1",
                        (house,)).fetchone()

    overrides = load_overrides(overrides_path)
    meta = {}
    for item_id, name, cls, sub, icon, found, quality in db.execute(
            "SELECT item_id, name, class_id, subclass_id, icon, found, quality FROM items"):
        meta[item_id] = {"name": name, "category": category_for(cls, sub), "icon": icon, "quality": quality}
    for item_id, o in overrides.items():
        meta.setdefault(item_id, {"name": None, "category": None, "icon": None}).update(
            {k: v for k, v in o.items() if v})

    used: set[int] = set()

    def ref_item(item_id: int, **extra) -> dict:
        used.add(item_id)
        return {"id": item_id, **extra}

    def stats(snap_id: int) -> dict[int, tuple]:
        return {r[0]: r[1:] for r in db.execute(
            "SELECT item_id, market_unit, listings, quantity FROM item_stats WHERE snapshot_id = ?", (snap_id,))}

    # Classements limités aux consommables et composants (les catégories du tableau),
    # hors commandes d'artisan (« Commission ») et caisses (« Crate »), dont les prix n'ont pas de sens à comparer.
    def eligible(i: int) -> bool:
        m = meta.get(i, {})
        name = m.get("name") or ""
        return bool(m.get("category")) and not re.search(r"Commission|^Caisse|Crate\b", name)

    now_stats = {i: v for i, v in stats(snap_now).items() if eligible(i)}
    all_now = stats(snap_now)
    cache: dict[int, dict] = {}
    periods: dict[str, dict] = {}
    partial_used = False

    for key, hours in PERIODS:
        target = t_now - hours * 3600
        tol = max(3600, hours * 3600 * 0.15)
        ref = db.execute(
            "SELECT id, taken_at FROM snapshots WHERE house_id = ? AND taken_at BETWEEN ? AND ? "
            "ORDER BY ABS(taken_at - ?) LIMIT 1", (house, target - tol, target + tol, target)).fetchone()
        if not ref:
            if partial_used or not oldest or t_now - oldest[1] < 1200:
                periods[key] = {"available": False}
                continue
            ref, partial_used = oldest, True          # historique trop court : plus ancien relevé
        if ref[0] not in cache:
            cache[ref[0]] = stats(ref[0])
        ref_stats = cache[ref[0]]

        changes = {}
        for item_id, (price, listings, qty) in now_stats.items():
            r = ref_stats.get(item_id)
            if (not r or listings < MIN_LISTINGS or r[1] < MIN_LISTINGS or r[0] <= 0
                    or qty < MIN_QUANTITY or r[2] < MIN_QUANTITY or r[0] < MIN_PRICE):
                continue
            changes[item_id] = price / r[0] - 1

        cats = []
        for ckey, label in CATEGORIES:
            vals = [c for i, c in changes.items() if meta.get(i, {}).get("category") == ckey]
            cats.append({"key": ckey, "label": label,
                         "change": statistics.median(vals) if vals else None,
                         "down": sum(1 for v in vals if v < -FLAT),
                         "up": sum(1 for v in vals if v > FLAT),
                         "items": len(vals)})

        gone = db.execute(
            "SELECT g.item_id, SUM(g.copper_gone), SUM(g.qty_gone) FROM item_gone g "
            "JOIN snapshots s ON s.id = g.snapshot_id WHERE s.house_id = ? AND s.taken_at > ? "
            "GROUP BY g.item_id ORDER BY 2 DESC", (house, ref[1])).fetchall()
        gone = [g for g in gone if eligible(g[0])]
        ranked = sorted(changes.items(), key=lambda kv: kv[1])
        blocks = sorted([(i, c) for i, c, _ in gone if i in changes][:BLOCKS_N],
                        key=lambda ic: changes[ic[0]])
        periods[key] = {
            "available": True,
            "hours": round((t_now - ref[1]) / 3600, 1),
            "reference_at": ref[1],
            "volume_gold": round(sum(c for _, c, _ in gone) / 10000),
            "up": sum(1 for v in changes.values() if v > FLAT),
            "flat": sum(1 for v in changes.values() if -FLAT <= v <= FLAT),
            "down": sum(1 for v in changes.values() if v < -FLAT),
            "categories": cats,
            "most_traded": [ref_item(i, gold=round(c / 10000), quantity=q) for i, c, q in gone[:TOP_N]],
            "risers": [ref_item(i, change=c) for i, c in reversed(ranked[-TOP_N:]) if c > 0],
            "fallers": [ref_item(i, change=c) for i, c in ranked[:TOP_N] if c < 0],
            "blocks": [[ref_item(i)["id"], round(c / 10000), round(changes[i], 4)] for i, c in blocks],
        }

    # Périodes longues : comparaison aux moyennes de TSM (pas de relevés horaires si anciens).
    try:
        tsm = {r[0]: r[1:] for r in db.execute("SELECT item_id, market, historical FROM tsm_realm")}
        tsm_reg = {r[0]: r[1:] for r in db.execute("SELECT item_id, avg_sale, sold_per_day FROM tsm_region")}
    except Exception:
        tsm, tsm_reg = {}, {}
    for key, col, label in (("14j", 0, "à la valeur de marché TSM (environ 14 j)"), ("60j", 1, "au prix historique TSM (60 j)")):
        changes = {}
        for item_id, (price, listings, qty) in now_stats.items():
            t = tsm.get(item_id)
            sold = (tsm_reg.get(item_id) or (0, 0))[1] or 0
            if (not t or not t[col] or t[col] < MIN_PRICE or listings < MIN_LISTINGS
                    or qty < MIN_QUANTITY or sold < 2):
                continue
            changes[item_id] = price / t[col] - 1
        if not changes:
            periods[key] = {"available": False}
            continue
        cats = []
        for ckey, clabel in CATEGORIES:
            vals = [c for i, c in changes.items() if meta.get(i, {}).get("category") == ckey]
            cats.append({"key": ckey, "label": clabel,
                         "change": statistics.median(vals) if vals else None,
                         "down": sum(1 for v in vals if v < -FLAT),
                         "up": sum(1 for v in vals if v > FLAT),
                         "items": len(vals)})
        # Volume : ventes par jour dans toute la région EU (TSM) x prix moyen de vente.
        daily = sorted(((i, (tsm_reg[i][0] or 0) * (tsm_reg[i][1] or 0)) for i in changes if i in tsm_reg),
                       key=lambda ic: -ic[1])
        ranked = sorted(changes.items(), key=lambda kv: kv[1])
        blocks = sorted(daily[:BLOCKS_N], key=lambda ic: changes[ic[0]])
        periods[key] = {
            "available": True,
            "source": "tsm",
            "reference_label": label,
            "hours": 336 if key == "14j" else 1440,
            "volume_gold": None,
            "region_daily_gold": round(sum(v for _, v in daily) / 10000),
            "up": sum(1 for v in changes.values() if v > FLAT),
            "flat": sum(1 for v in changes.values() if -FLAT <= v <= FLAT),
            "down": sum(1 for v in changes.values() if v < -FLAT),
            "categories": cats,
            "most_traded": [ref_item(i, gold=round(v / 10000)) for i, v in daily[:TOP_N]],
            "risers": [ref_item(i, change=c) for i, c in reversed(ranked[-TOP_N:]) if c > 0],
            "fallers": [ref_item(i, change=c) for i, c in ranked[:TOP_N] if c < 0],
            "blocks": [[ref_item(i)["id"], round(v / 10000), round(changes[i], 4)] for i, v in blocks],
        }

    events = build_events(db, snap_now, t_now, ref_item, os.path.join(os.path.dirname(overrides_path) or ".", "events.json"))
    advice, verdicts = build_advice(db, house, snap_now, ref_item, meta, events)
    expert = build_expert(db, house, snap_now, t_now, meta, eligible, verdicts)
    crafts = build_crafts(db, snap_now, os.path.join(os.path.dirname(overrides_path) or ".", "recipes.json"))
    consumables = build_consumables(db, snap_now, os.path.join(os.path.dirname(overrides_path) or ".", "consumables.json"))

    notes = ["Volumes et « plus échangés » sont des estimations : annonces disparues entre deux relevés, "
             "hors expirations probables. Les annulations y sont comptées."]
    status = {i: f for i, f in db.execute("SELECT item_id, found FROM items")}
    pending = sum(1 for i in all_now if i not in status)
    if pending:
        notes.append(f"{pending} objets en vente attendent encore leur nom et leur icône (récupérés par lots à chaque relevé).")
    if not any(p["available"] for p in periods.values()):
        notes.append("Un seul relevé pour l'instant : les variations apparaîtront au prochain passage.")

    return {
        "demo": False,
        "house_id": house,
        "generated_at": int(time.time()),
        "snapshot_at": t_now,
        "history_hours": round((t_now - oldest[1]) / 3600, 1),
        "periods": periods,
        "advice": advice,
        "events": events,
        "_crafts": crafts,
        "_consumables": consumables,
        "items": {str(i): {"name": meta.get(i, {}).get("name") or f"Objet n° {i}",
                           "icon": meta.get(i, {}).get("icon"),
                           "q": meta.get(i, {}).get("quality")} for i in sorted(used)},
        "notes": notes,
        "_expert": expert,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("WOW_DB", "data/ah.sqlite"))
    ap.add_argument("--house", type=int, default=int(os.environ["WOW_HOUSE_ID"]) if os.environ.get("WOW_HOUSE_ID") else None)
    ap.add_argument("--overrides", default="data/item_overrides.json")
    ap.add_argument("--out", default="site/dashboard.json")
    a = ap.parse_args()
    data = build(a.db, a.house, a.overrides)
    expert = data.pop("_expert")
    crafts = data.pop("_crafts")
    consumables = data.pop("_consumables")
    with open(os.path.join(os.path.dirname(a.out) or ".", "consos.json"), "w", encoding="utf-8") as f:
        json.dump(consumables, f, ensure_ascii=False, separators=(",", ":"))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(os.path.join(os.path.dirname(a.out) or ".", "expert.json"), "w", encoding="utf-8") as f:
        json.dump(expert, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(os.path.dirname(a.out) or ".", "crafts.json"), "w", encoding="utf-8") as f:
        json.dump(crafts, f, ensure_ascii=False, separators=(",", ":"))
    db = store.connect(a.db)
    house = a.house or db.execute("SELECT house_id FROM snapshots ORDER BY taken_at DESC LIMIT 1").fetchone()[0]
    n = build_terminal(db, house, [r[0] for r in expert["rows"]], os.path.join(os.path.dirname(a.out) or ".", "t"))
    print(f"Terminal : {n} fichiers.")
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{a.out} écrit.")


if __name__ == "__main__":
    main()
