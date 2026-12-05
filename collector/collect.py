"""Collecteur horaire : prend un instantané d'une maison de vente de WoW: Forever.

Usage :
  python collector/collect.py --list-houses           # affiche les jeux de règles et maisons
  python collector/collect.py                         # prend un instantané

Variables d'environnement :
  BNET_CLIENT_ID, BNET_CLIENT_SECRET   identifiants API Battle.net (obligatoires)
  WOW_REGION      eu par défaut
  WOW_RULESET_ID  1 par défaut (JcJ en EU d'après les relevés de la communauté)
  WOW_HOUSE_ID    maison à suivre (voir --list-houses)
  WOW_DB          data/ah.sqlite par défaut
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(__file__))
from blizzard import Client  # noqa: E402
import store  # noqa: E402

KEEP_SECONDS = 8 * 24 * 3600          # 8 jours d'historique
MAX_NEW_ITEMS_PER_RUN = 8000          # fiches objets à récupérer par passage (le budget de temps reste la limite)
LANG = "en_GB"                        # langue des noms d'objets (anglais, comme dans le client de Greg)
ITEM_FETCH_BUDGET = 8 * 60            # secondes maximum passées sur les fiches par passage
REFETCH_MISSING_AFTER = 7 * 24 * 3600
FLAVORS = ("forever", "classic1x")     # bases d'objets essayées dans l'ordre


def env(name: str, default: str | None = None) -> str:
    val = os.environ.get(name, default)
    if val is None:
        sys.exit(f"Variable d'environnement manquante : {name}")
    return val


def listings_from(payload) -> list[tuple[int, int, int, int, str | None]]:
    """(auction_id, item_id, quantity, unit_price, time_left) ; ignore les enchères sans rachat."""
    out = []
    for a in (payload or {}).get("auctions") or []:
        qty = int(a.get("quantity") or 1)
        if "unit_price" in a:
            unit = int(a["unit_price"])
        elif a.get("buyout"):
            unit = int(a["buyout"]) // max(qty, 1)
        else:
            continue
        if unit <= 0:
            continue
        out.append((int(a["id"]), int(a["item"]["id"]), qty, unit, a.get("time_left")))
    return out


def merge_listings(auctions, commodities):
    """Réunit objets et marchandises sans doublon.

    Depuis le 3 décembre, une même annonce peut revenir dans les deux réponses
    (même numéro, même objet) : on ne la garde qu'une fois. Si un numéro sert à
    deux objets différents, la marchandise reçoit un numéro négatif.
    """
    seen: dict[int, int] = {}
    out = []
    dups = clashes = 0
    for row in auctions:
        if row[0] in seen:
            dups += 1
            continue
        seen[row[0]] = row[1]
        out.append(row)
    for row in commodities:
        aid = row[0]
        if aid in seen:
            if seen[aid] == row[1]:
                dups += 1
                continue
            clashes += 1
            aid = -aid
            if aid in seen:
                continue
            row = (aid, *row[1:])
        seen[aid] = row[1]
        out.append(row)
    if dups or clashes:
        print(f"Annonces en double ignorées : {dups}, numéros partagés entre objets : {clashes}", flush=True)
    return out


def aggregate(listings):
    """Agrège par objet : min, prix de marché, médiane, quantité, annonces."""
    by_item: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for _aid, item_id, qty, unit, _tl in listings:
        by_item[item_id].append((unit, qty))
    rows = []
    for item_id, lots in by_item.items():
        lots.sort()
        total = sum(q for _, q in lots)
        # Prix de marché : moyenne pondérée des 15 % d'unités les moins chères
        # (au moins une unité). Résiste mieux aux annonces isolées que le minimum.
        target = max(1, int(total * 0.15))
        acc = cost = 0
        for unit, q in lots:
            take = min(q, target - acc)
            acc += take
            cost += take * unit
            if acc >= target:
                break
        market = cost // acc
        half = total / 2
        run = 0
        median = lots[-1][0]
        for unit, q in lots:
            run += q
            if run >= half:
                median = unit
                break
        rows.append((item_id, lots[0][0], market, median, total, len(lots)))
    return rows


def estimate_gone(prev: dict[int, tuple], current: dict[int, tuple]):
    """Quantités probablement vendues depuis le passage précédent, par objet.

    Une annonce absente du nouveau passage a été vendue, annulée ou a expiré.
    - On écarte celles qui étaient en SHORT ou MEDIUM (moins de 2 h) : elles ont
      pu expirer entre deux relevés horaires.
    - On écarte celles remplacées par une nouvelle annonce du même objet et de
      même quantité : c'est presque toujours une annonce retirée puis reposée
      moins cher (guerre de prix), pas une vente.
    Le résultat reste une estimation, sans doute encore un peu haute.
    """
    reposts: Counter = Counter()
    for aid, (item_id, qty, _u, _tl) in current.items():
        if aid not in prev:
            reposts[(item_id, qty)] += 1
    gone: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for aid, (item_id, qty, unit, time_left) in prev.items():
        now = current.get(aid)
        if now is None:
            if time_left in ("SHORT", "MEDIUM"):
                continue
            if reposts[(item_id, qty)] > 0:
                reposts[(item_id, qty)] -= 1
                continue
            lost = qty
        else:
            lost = qty - now[1]          # vente partielle d'une marchandise
            if lost <= 0:
                continue
        g = gone[item_id]
        g[0] += lost
        g[1] += lost * unit
    return [(item_id, q, c) for item_id, (q, c) in gone.items()]


def count_new(prev: dict[int, tuple], current: dict[int, tuple]):
    """Annonces apparues depuis le passage précédent : (objet, unités, annonces)."""
    new: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for aid, (item_id, qty, _u, _tl) in current.items():
        if aid not in prev:
            n = new[item_id]
            n[0] += qty
            n[1] += 1
    return [(item_id, q, k) for item_id, (q, k) in new.items()]


def refresh_items(db, client: Client, item_ids, now: int) -> int:
    """Récupère nom, classe et icône des objets inconnus, les plus importants d'abord.

    item_ids doit être trié par importance (valeur en vente décroissante).
    found : 1 = fiche trouvée, 0 = ancienne absence à réessayer, 2 = absent partout.
    Les fiches enregistrées avec un nom dans une autre langue (lang différent de LANG)
    sont reprises après les objets inconnus, en gardant leur icône.
    """
    known = {row[0]: row[1:] for row in db.execute("SELECT item_id, found, fetched_at, lang, icon FROM items")}
    todo = [i for i in item_ids
            if i not in known or known[i][0] == 0
            or (known[i][0] == 2 and now - known[i][1] > REFETCH_MISSING_AFTER)]
    relabel = [i for i in item_ids if i in known and known[i][0] == 1 and known[i][2] != LANG]
    on_sale = set(item_ids)
    relabel += [i for i, k in known.items() if k[0] == 1 and k[2] != LANG and i not in on_sale]
    todo = (todo + relabel)[:MAX_NEW_ITEMS_PER_RUN]

    deadline = time.time() + ITEM_FETCH_BUDGET

    def fetch(item_id: int):
        if time.time() > deadline:
            return item_id, "skip", None             # réessayé au prochain passage
        try:
            return fetch_one(item_id)
        except Exception as e:                       # une fiche ratée ne bloque pas le relevé
            print(f"Fiche {item_id} ignorée : {e}", flush=True)
            return item_id, "skip", None

    def fetch_one(item_id: int):
        data = flavor = None
        for flavor in FLAVORS:
            data = client.item(item_id, flavor)
            if data is not None:
                break
        if data is None:
            return item_id, None, None
        icon = (known.get(item_id) or (None,) * 4)[3]
        if icon:
            return item_id, data, icon               # changement de langue : l'icône est déjà connue
        for fl in dict.fromkeys((flavor, *FLAVORS)):
            media = client.item_media(item_id, fl)
            for asset in (media or {}).get("assets") or []:
                if asset.get("key") == "icon":
                    icon = asset.get("value")
            if icon:
                break
        return item_id, data, icon

    client._auth()                                   # un seul jeton pour tous les fils
    with ThreadPoolExecutor(max_workers=8) as pool:
        for item_id, data, icon in pool.map(fetch, todo):
            if data == "skip":
                continue
            if data is None:
                db.execute("INSERT OR REPLACE INTO items VALUES (?,?,?,?,?,?,2,?,?)",
                           (item_id, None, None, None, None, None, now, LANG))
                continue
            name = data.get("name")
            if isinstance(name, dict):                # si locale non respectée
                name = name.get(LANG) or name.get("en_US") or next(iter(name.values()), None)
            db.execute("INSERT OR REPLACE INTO items VALUES (?,?,?,?,?,?,1,?,?)", (
                item_id, name,
                (data.get("item_class") or {}).get("id"),
                (data.get("item_subclass") or {}).get("id"),
                (data.get("quality") or {}).get("type"),
                icon, now, LANG))
    return len(todo)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-houses", action="store_true")
    args = ap.parse_args()

    client = Client(env("BNET_CLIENT_ID"), env("BNET_CLIENT_SECRET"), env("WOW_REGION", "eu"), locale=LANG)
    ruleset_id = int(env("WOW_RULESET_ID", "1"))

    if args.list_houses:
        idx = client.rulesets() or {}
        print("Clés de l'index des jeux de règles :", sorted(idx))
        for r in idx.get("rulesets", []):
            detail = client.get(f"/data/wow/ruleset/{r.get('id')}", "dynamic") or {}
            print(f"jeu de règles {r.get('id')}: {r.get('name') or detail.get('name')}")
        print(f"Maisons du jeu de règles {ruleset_id} (objets / marchandises en vente) :")
        for h in (client.houses(ruleset_id) or {}).get("auctions", []):
            hid = h.get("id")
            n_items = len((client.house_auctions(ruleset_id, hid) or {}).get("auctions") or [])
            n_comm = len((client.house_commodities(ruleset_id, hid) or {}).get("auctions") or [])
            print(f"  maison {hid}: {h.get('name')}  {n_items} / {n_comm}")
        return

    house_id = int(env("WOW_HOUSE_ID"))
    db = store.connect(env("WOW_DB", "data/ah.sqlite"))
    now = int(time.time())

    listings = merge_listings(listings_from(client.house_auctions(ruleset_id, house_id)),
                              listings_from(client.house_commodities(ruleset_id, house_id)))
    if not listings:
        sys.exit("Aucune annonce reçue : l'API a peut-être changé. Rien n'est enregistré.")

    prev_ids = {r[0] for r in db.execute("SELECT auction_id FROM last_listings WHERE house_id = ?", (house_id,))}
    cur_ids = {l[0] for l in listings}
    if prev_ids and prev_ids == cur_ids:
        print("Données de Blizzard inchangées depuis le dernier relevé : rien d'enregistré.")
        return
    if prev_ids:
        print(f"Annonces encore présentes depuis le dernier relevé : {len(prev_ids & cur_ids) / len(prev_ids):.1%}")

    with db:
        cur = db.execute("INSERT INTO snapshots (house_id, taken_at, n_auctions) VALUES (?,?,?)",
                         (house_id, now, len(listings)))
        snap = cur.lastrowid
        db.executemany("INSERT INTO item_stats VALUES (?,?,?,?,?,?,?)",
                       [(snap, *row) for row in aggregate(listings)])

        prev = {aid: (item, qty, unit, tl) for aid, item, qty, unit, tl in db.execute(
            "SELECT auction_id, item_id, quantity, unit_price, time_left FROM last_listings WHERE house_id = ?",
            (house_id,))}
        current = {aid: (item, qty, unit, tl) for aid, item, qty, unit, tl in listings}
        if prev:
            db.executemany("INSERT INTO item_gone VALUES (?,?,?,?)",
                           [(snap, *row) for row in estimate_gone(prev, current)])
            db.executemany("INSERT INTO item_new VALUES (?,?,?,?)",
                           [(snap, *row) for row in count_new(prev, current)])
        db.execute("DELETE FROM last_listings WHERE house_id = ?", (house_id,))
        db.executemany("INSERT INTO last_listings VALUES (?,?,?,?,?,?)",
                       [(house_id, *row) for row in listings])

        value: dict[int, int] = defaultdict(int)
        for _aid, item_id, qty, unit, _tl in listings:
            value[item_id] += qty * unit
        fetched = refresh_items(db, client, sorted(value, key=value.get, reverse=True), now)
        store.prune(db, KEEP_SECONDS, now)

    db.execute("VACUUM")
    print(f"Instantané {snap} : {len(listings)} annonces, {len({l[1] for l in listings})} objets distincts, {fetched} fiches objets récupérées.")


if __name__ == "__main__":
    main()
