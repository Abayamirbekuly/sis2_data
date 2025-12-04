"""Loader: writes cleaned data into SQLite database at `project/data/output.db`.
"""
import os
import sqlite3
import logging
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(ROOT, "data")
CLEAN_CSV = os.path.join(DATA_DIR, "clean_products.csv")
DB_PATH = os.path.join(DATA_DIR, "output.db")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("kaspi_loader")


def ensure_table(conn: sqlite3.Connection):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            rating REAL,
            reviews_count INTEGER,
            link TEXT UNIQUE
        )
        """
    )


def load(csv_path: str = CLEAN_CSV, db_path: str = DB_PATH):
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Clean CSV not found: {csv_path}")

    df = pd.read_csv(csv_path)

    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        ensure_table(conn)
        cur = conn.cursor()
        inserted = 0
        for _, row in df.iterrows():
            try:
                cur.execute(
                    "INSERT OR IGNORE INTO products (name, price, rating, reviews_count, link) VALUES (?,?,?,?,?)",
                    (
                        row.get("name"),
                        int(row.get("price")),
                        float(row.get("rating") or 0.0),
                        int(row.get("reviews_count") or 0),
                        row.get("link"),
                    ),
                )
                if cur.rowcount:
                    inserted += 1
            except Exception as e:
                logger.warning("Failed to insert row: %s", e)
                continue
        conn.commit()
        logger.info("Loaded %d rows into %s", inserted, db_path)
    finally:
        conn.close()


if __name__ == "__main__":
    load()
