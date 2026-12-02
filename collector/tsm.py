"""Import des données publiques de TradeSkillMaster (moyennes de prix et ventes).

Source : https://tradeskillmaster.com/public-data
Conditions : citer « Pricing data from TradeSkillMaster » avec un lien partout où
les données sont montrées, et ne télécharger chaque fichier qu'une fois par mise
à jour (environ 3 h pour le royaume, 1 jour pour la région).

Usage : python collector/tsm.py   (n'échoue jamais : TSM est un complément)
"""
from __future__ import annotations

import csv
import io
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
import store  # noqa: E402

BASE = "https://public-data.tradeskillmaster.com"
REALM_EVERY = 3 * 3600
REGION_EVERY = 20 * 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS tsm_realm (
    item_id INTEGER PRIMARY KEY, market INTEGER, min_buyout INTEGER,
    recent INTEGER, historical INTEGER, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS tsm_region (
    item_id INTEGER PRIMARY KEY, market INTEGER, historical INTEGER,
    avg_sale INTEGER, sale_rate REAL, sold_per_day REAL, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS tsm_fetch (
    file TEXT PRIMARY KEY, fetched_at INTEGER NOT NULL
);
"""


def num(v, cast=int):
    try:
        return cast(float(v)) if v not in (None, "") else None
    except ValueError:
        return None


def download(path: str) -> list[dict] | None:
    req = urllib.request.Request(f"{BASE}/{path}", headers={"User-Agent": "wow-forever-hv-dashboard"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"TSM : {path} indisponible ({e})")
        return None
    return list(csv.DictReader(io.StringIO(text)))


def main() -> None:
    db = store.connect(os.environ.get("WOW_DB", "data/ah.sqlite"))
    db.executescript(SCHEMA)
    game = os.environ.get("TSM_GAME", "forever")
    region = os.environ.get("WOW_REGION", "eu")
    realm = os.environ.get("TSM_REALM", "pvp-horde")
    now = int(time.time())
    last = dict(db.execute("SELECT file, fetched_at FROM tsm_fetch"))

    jobs = [
        (f"{game}/{region}/realm/{realm}/items.csv", REALM_EVERY, "tsm_realm",
         lambda r: (num(r["itemId"]), num(r.get("marketValue")), num(r.get("minBuyout")),
                    num(r.get("recent")), num(r.get("historical")), r.get("updatedAt"))),
        (f"{game}/{region}/region/items.csv", REGION_EVERY, "tsm_region",
         lambda r: (num(r["itemId"]), num(r.get("marketValue")), num(r.get("historical")),
                    num(r.get("avgSalePrice")), num(r.get("saleRate"), float),
                    num(r.get("soldPerDay"), float), r.get("updatedAt"))),
    ]
    for path, every, table, row in jobs:
        if now - last.get(path, 0) < every:
            print(f"TSM : {path} déjà à jour")
            continue
        rows = download(path)
        if not rows:
            continue
        values = [row(r) for r in rows if r.get("itemId")]
        with db:
            db.execute(f"DELETE FROM {table}")
            db.executemany(f"INSERT OR REPLACE INTO {table} VALUES ({','.join('?' * len(values[0]))})", values)
            db.execute("INSERT OR REPLACE INTO tsm_fetch VALUES (?, ?)", (path, now))
        print(f"TSM : {path} importé, {len(values)} objets (données du {rows[0].get('updatedAt')})")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # TSM ne doit jamais bloquer le relevé
        print(f"TSM : import ignoré ({e})")
