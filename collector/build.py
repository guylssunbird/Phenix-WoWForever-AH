"""Calcule dashboard.json (variations sur 24 h) à partir de la base SQLite.

Usage : python collector/build.py [--db data/ah.sqlite] [--out site/dashboard.json]
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from categories import CATEGORIES, category_for  # noqa: E402
import store  # noqa: E402

DAY = 24 * 3600
REF_TOLERANCE = 3 * 3600      # l'instantané de référence doit être à 24 h ± 3 h
MIN_LISTINGS = 5              # liquidité minimale pour compter un objet
MIN_QUANTITY = 10             # unités en vente minimales aux deux relevés
FLAT = 0.01                   # sous 1 %, un objet est considéré stable
TOP_N = 10


def load_overrides(path: str) -> dict[int, dict]:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {int(k): v for k, v in json.load(f).items() if not k.startswith("_")}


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
    ref = db.execute(
        "SELECT id, taken_at FROM snapshots WHERE house_id = ? AND taken_at BETWEEN ? AND ? "
        "ORDER BY ABS(taken_at - ?) LIMIT 1",
        (house, t_now - DAY - REF_TOLERANCE, t_now - DAY + REF_TOLERANCE, t_now - DAY)).fetchone()
    if not ref:
        # Moins de 24 h d'historique : on compare au plus ancien relevé disponible.
        ref = db.execute(
            "SELECT id, taken_at FROM snapshots WHERE house_id = ? AND taken_at <= ? "
            "ORDER BY taken_at LIMIT 1", (house, t_now - 1200)).fetchone()

    overrides = load_overrides(overrides_path)
    meta = {}
    for item_id, name, cls, sub, icon, found in db.execute(
            "SELECT item_id, name, class_id, subclass_id, icon, found FROM items"):
        meta[item_id] = {"name": name, "category": category_for(cls, sub), "icon": icon}
    for item_id, o in overrides.items():
        meta.setdefault(item_id, {"name": None, "category": None, "icon": None}).update(
            {k: v for k, v in o.items() if v})

    def describe(item_id: int) -> dict:
        m = meta.get(item_id, {})
        return {"id": item_id, "name": m.get("name") or f"Objet n° {item_id}", "icon": m.get("icon")}

    now_stats = {r[0]: r[1:] for r in db.execute(
        "SELECT item_id, market_unit, listings, quantity FROM item_stats WHERE snapshot_id = ?", (snap_now,))}

    out = {
        "demo": False,
        "house_id": house,
        "generated_at": int(time.time()),
        "snapshot_at": t_now,
        "reference_at": ref[1] if ref else None,
        "window_hours": round((t_now - ref[1]) / 3600, 1) if ref else None,
        "categories": [],
        "most_traded": [],
        "risers": [],
        "fallers": [],
        "notes": [],
    }

    if ref:
        ref_stats = {r[0]: r[1:] for r in db.execute(
            "SELECT item_id, market_unit, listings, quantity FROM item_stats WHERE snapshot_id = ?", (ref[0],))}
        changes = {}
        for item_id, (price, listings, _q) in now_stats.items():
            r = ref_stats.get(item_id)
            if (not r or listings < MIN_LISTINGS or r[1] < MIN_LISTINGS or r[0] <= 0
                    or _q < MIN_QUANTITY or r[2] < MIN_QUANTITY):
                continue
            changes[item_id] = price / r[0] - 1

        for key, label in CATEGORIES:
            vals = [c for i, c in changes.items() if meta.get(i, {}).get("category") == key]
            out["categories"].append({
                "key": key, "label": label,
                "change": statistics.median(vals) if vals else None,
                "down": sum(1 for v in vals if v < -FLAT),
                "up": sum(1 for v in vals if v > FLAT),
                "items": len(vals),
            })
        ranked = sorted(changes.items(), key=lambda kv: kv[1])
        out["risers"] = [{**describe(i), "change": c} for i, c in reversed(ranked[-TOP_N:]) if c > 0]
        out["fallers"] = [{**describe(i), "change": c} for i, c in ranked[:TOP_N] if c < 0]
    else:
        out["notes"].append("Un seul relevé pour l'instant : les variations apparaîtront au prochain passage.")
        out["categories"] = [{"key": k, "label": l, "change": None, "down": 0, "up": 0, "items": 0}
                             for k, l in CATEGORIES]

    traded = db.execute(
        "SELECT g.item_id, SUM(g.copper_gone), SUM(g.qty_gone) FROM item_gone g "
        "JOIN snapshots s ON s.id = g.snapshot_id WHERE s.house_id = ? AND s.taken_at > ? "
        "GROUP BY g.item_id ORDER BY 2 DESC LIMIT ?", (house, t_now - DAY, TOP_N)).fetchall()
    out["most_traded"] = [{**describe(i), "gold": copper / 10000, "quantity": qty} for i, copper, qty in traded]
    out["notes"].append("« Les plus échangés » est une estimation : annonces disparues entre deux passages, "
                        "hors expirations probables. Les annulations y sont comptées.")
    status = {i: f for i, f in db.execute("SELECT item_id, found FROM items")}
    missing = sum(1 for i in now_stats if status.get(i) == 2 and i not in overrides)
    pending = sum(1 for i in now_stats if i not in status)
    if pending:
        out["notes"].append(f"{pending} objets en vente attendent encore leur nom et leur icône (récupérés par lots à chaque relevé).")
    if missing:
        out["notes"].append(f"{missing} objets en vente n'ont de fiche ni dans la base Forever ni dans la base Classic.")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("WOW_DB", "data/ah.sqlite"))
    ap.add_argument("--house", type=int, default=int(os.environ["WOW_HOUSE_ID"]) if os.environ.get("WOW_HOUSE_ID") else None)
    ap.add_argument("--overrides", default="data/item_overrides.json")
    ap.add_argument("--out", default="site/dashboard.json")
    a = ap.parse_args()
    data = build(a.db, a.house, a.overrides)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{a.out} écrit.")


if __name__ == "__main__":
    main()
