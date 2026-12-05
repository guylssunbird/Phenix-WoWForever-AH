"""Stockage SQLite des instantanés horaires.

On ne garde pas les annonces brutes (environ 9 Mo par maison et par heure),
seulement des agrégats par objet, plus la liste des annonces du dernier
passage pour estimer ce qui a été vendu entre deux passages.
"""
from __future__ import annotations

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id          INTEGER PRIMARY KEY,
    house_id    INTEGER NOT NULL,
    taken_at    INTEGER NOT NULL,          -- horodatage Unix (UTC)
    n_auctions  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS snapshots_house_time ON snapshots(house_id, taken_at);

-- Agrégats par objet et par instantané. Prix en pièces de cuivre, à l'unité.
CREATE TABLE IF NOT EXISTS item_stats (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    item_id     INTEGER NOT NULL,
    min_unit    INTEGER NOT NULL,          -- prix unitaire le plus bas
    market_unit INTEGER NOT NULL,          -- moyenne pondérée des 15 % d'unités les moins chères
    median_unit INTEGER NOT NULL,
    quantity    INTEGER NOT NULL,          -- unités en vente
    listings    INTEGER NOT NULL,          -- nombre d'annonces
    PRIMARY KEY (snapshot_id, item_id)
);

-- ESTIMATION des ventes : annonces disparues (ou quantités réduites) entre
-- deux passages, hors annonces qui allaient expirer. Inclut donc aussi les
-- annulations : c'est une borne haute, pas un chiffre de ventes réel.
CREATE TABLE IF NOT EXISTS item_gone (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    item_id     INTEGER NOT NULL,
    qty_gone    INTEGER NOT NULL,
    copper_gone INTEGER NOT NULL,
    PRIMARY KEY (snapshot_id, item_id)
);

-- Annonces apparues depuis le passage précédent (nouvelles mises en vente).
CREATE TABLE IF NOT EXISTS item_new (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    item_id     INTEGER NOT NULL,
    qty_new     INTEGER NOT NULL,
    n_new       INTEGER NOT NULL,          -- nombre d'annonces
    PRIMARY KEY (snapshot_id, item_id)
);

-- Annonces vues au dernier passage, par maison (remplacées à chaque passage).
CREATE TABLE IF NOT EXISTS last_listings (
    house_id   INTEGER NOT NULL,
    auction_id INTEGER NOT NULL,
    item_id    INTEGER NOT NULL,
    quantity   INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,
    time_left  TEXT,
    PRIMARY KEY (house_id, auction_id)
);

-- Fiches objets (nom anglais depuis le 5 décembre, classe, icône). Beaucoup d'objets de Forever
-- n'ont pas de fiche dans l'API : found = 0, à compléter via item_overrides.json.
CREATE TABLE IF NOT EXISTS items (
    item_id     INTEGER PRIMARY KEY,
    name        TEXT,
    class_id    INTEGER,
    subclass_id INTEGER,
    quality     TEXT,
    icon        TEXT,
    found       INTEGER NOT NULL,
    fetched_at  INTEGER NOT NULL,
    lang        TEXT                       -- langue du nom (en_GB) ; NULL = ancien nom français
);
"""


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    cols = {r[1] for r in db.execute("PRAGMA table_info(items)")}
    if "lang" not in cols:                    # bases créées avant le passage aux noms anglais
        db.execute("ALTER TABLE items ADD COLUMN lang TEXT")
    return db


def prune(db: sqlite3.Connection, keep_seconds: int, now: int) -> None:
    db.execute("DELETE FROM snapshots WHERE taken_at < ?", (now - keep_seconds,))
