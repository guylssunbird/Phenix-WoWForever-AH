"""Génère des données FICTIVES pour tester la chaîne complète sans clé API.

Simule 7 jours de passages horaires (annonces, ventes, expirations), les fait passer
par les mêmes fonctions que le vrai collecteur, puis produit un dashboard.json
marqué demo = true. Aucun prix produit ici ne reflète le jeu.

Usage : python collector/demo.py [--out site/dashboard.json]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(__file__))
import build  # noqa: E402
import collect  # noqa: E402
import store  # noqa: E402

# Noms d'objets réels (en anglais, comme sur le site), identifiants et prix inventés.
ITEMS = {
    "flacons": ["Flask of Supreme Power", "Flask of the Titans", "Flask of Distilled Wisdom", "Flask of Chromatic Resistance"],
    "elixirs": ["Elixir of the Mongoose", "Elixir of Giants", "Elixir of Greater Firepower", "Elixir of Shadow Power"],
    "potions": ["Major Healing Potion", "Major Mana Potion", "Mighty Rage Potion", "Greater Fire Protection Potion"],
    "huiles": ["Brilliant Mana Oil", "Brilliant Wizard Oil", "Dense Sharpening Stone", "Dense Weightstone"],
    "nourriture": ["Grilled Squid", "Nightfin Soup", "Smoked Desert Dumplings", "Dirge's Kickin' Chimaerok Chops"],
    "parchemins": ["Scroll of Spirit IV", "Scroll of Intellect IV", "Scroll of Protection IV", "Scroll of Strength IV"],
    "divers": ["Heavy Runecloth Bandage", "Free Action Potion", "Limited Invulnerability Potion", "Restorative Potion"],
    "tissu": ["Runecloth", "Felcloth", "Mageweave Cloth", "Mooncloth"],
    "metaux": ["Arcanite Bar", "Thorium Bar", "Thorium Ore", "Truesilver Bar"],
    "cuir": ["Rugged Leather", "Cured Rugged Hide", "Heavy Hide", "Heavy Leather"],
    "herbes": ["Black Lotus", "Plaguebloom", "Dreamfoil", "Mountain Silversage"],
    "enchantement": ["Large Brilliant Shard", "Illusion Dust", "Greater Eternal Essence", "Small Brilliant Shard"],
    "autres": ["Arcane Crystal", "Essence of Earth", "Heart of Fire", "Silver Rod"],
}
HOUSE = 0
TL = ["SHORT", "MEDIUM", "LONG", "VERY_LONG"]


def simulate(db_path: str, seed: int = 7):
    rng = random.Random(seed)
    catalog = {}
    item_id = 900001
    for cat, names in ITEMS.items():
        for name in names:
            catalog[item_id] = {"name": name, "category": cat,
                                "price": rng.choice([0.05, 0.2, 0.8, 2, 6, 15, 40]) * 10000 * rng.uniform(.6, 1.6),
                                "trend": rng.gauss(0, .003), "demand": rng.uniform(.05, .35)}
            item_id += 1

    db = store.connect(db_path)
    live: dict[int, list] = {}
    next_aid = 1
    t0 = int(time.time()) - (26 * 7 - 1) * 3600
    for h in range(26 * 7):
        now = t0 + h * 3600
        # ventes, expirations
        for aid in list(live):
            it = catalog[live[aid][0]]
            if rng.random() < it["demand"] or live[aid][4] == "SHORT":
                del live[aid]
            else:
                live[aid][4] = TL[max(0, TL.index(live[aid][4]) - (1 if rng.random() < .3 else 0))]
        # nouvelles annonces
        for iid, it in catalog.items():
            it["price"] *= 1 + it["trend"] + rng.gauss(0, .012)
            for _ in range(rng.randint(1, 6)):
                live[next_aid] = [iid, rng.choice([1, 1, 5, 10, 20]), int(it["price"] * rng.uniform(.9, 1.4)), 0, rng.choice(TL[1:])]
                next_aid += 1
        listings = [(aid, v[0], v[1], v[2], v[4]) for aid, v in live.items()]
        with db:
            snap = db.execute("INSERT INTO snapshots (house_id, taken_at, n_auctions) VALUES (?,?,?)",
                              (HOUSE, now, len(listings))).lastrowid
            db.executemany("INSERT INTO item_stats VALUES (?,?,?,?,?,?,?)",
                           [(snap, *r) for r in collect.aggregate(listings)])
            prev = {aid: (i, q, u, tl) for aid, i, q, u, tl in db.execute(
                "SELECT auction_id, item_id, quantity, unit_price, time_left FROM last_listings WHERE house_id=?", (HOUSE,))}
            cur = {aid: (i, q, u, tl) for aid, i, q, u, tl in listings}
            if prev:
                db.executemany("INSERT INTO item_gone VALUES (?,?,?,?)",
                               [(snap, *r) for r in collect.estimate_gone(prev, cur)])
                db.executemany("INSERT INTO item_new VALUES (?,?,?,?)",
                               [(snap, *r) for r in collect.count_new(prev, cur)])
            db.execute("DELETE FROM last_listings WHERE house_id=?", (HOUSE,))
            db.executemany("INSERT INTO last_listings VALUES (?,?,?,?,?,?)", [(HOUSE, *l) for l in listings])
    db.close()
    return {str(i): {"name": c["name"], "category": c["category"]} for i, c in catalog.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site/dashboard.json")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        dbp = os.path.join(tmp, "demo.sqlite")
        ov = os.path.join(tmp, "overrides.json")
        with open(ov, "w", encoding="utf-8") as f:
            json.dump(simulate(dbp), f, ensure_ascii=False)
        data = build.build(dbp, HOUSE, ov)
        expert_rows = [r[0] for r in data["_expert"]["rows"]]
        build.build_terminal(store.connect(dbp), HOUSE, expert_rows, os.path.join(os.path.dirname(a.out) or ".", "t"))
    data["demo"] = True
    data["notes"].insert(0, "DONNÉES FICTIVES : générées par simulation, aucun prix ne vient du jeu.")
    expert = data.pop("_expert")
    data.pop("_crafts", None)
    data.pop("_consumables", None)
    expert["demo"] = True
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(os.path.join(os.path.dirname(a.out) or ".", "expert.json"), "w", encoding="utf-8") as f:
        json.dump(expert, f, ensure_ascii=False, separators=(",", ":"))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{a.out} écrit (fictif).")


if __name__ == "__main__":
    main()
