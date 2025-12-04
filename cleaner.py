"""Data cleaning utilities for Kaspi pipeline.

Reads raw JSON from `project/data/raw_products.json` and writes cleaned CSV to `project/data/clean_products.csv`.
"""
import os
import json
import logging
import pandas as pd
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(ROOT, "data")
RAW_PATH = os.path.join(DATA_DIR, "raw_products.json")
CLEAN_CSV = os.path.join(DATA_DIR, "clean_products.csv")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("kaspi_cleaner")


def _normalize_text(s: str) -> str:
    if s is None:
        return None
    s = str(s).strip()
    # collapse whitespace
    s = re.sub(r"\s+", " ", s)
    return s


def clean(raw_path: str = RAW_PATH, out_csv: str = CLEAN_CSV) -> pd.DataFrame:
    if not os.path.exists(raw_path):
        raise FileNotFoundError(f"Raw file not found: {raw_path}")

    with open(raw_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    df = pd.DataFrame(raw)

    # Normalize text fields
    if "name" in df.columns:
        df["name"] = df["name"].apply(_normalize_text)

    # Remove rows missing a name
    df = df[df["name"].notna()]

    # Price conversion
    def to_int_price(x):
        try:
            if x is None or (isinstance(x, float) and pd.isna(x)):
                return None
            if isinstance(x, (int,)):
                return int(x)
            s = str(x)
            s = re.sub(r"[^0-9]", "", s)
            return int(s) if s else None
        except Exception:
            return None

    df["price"] = df.get("price").apply(to_int_price)

    # Rating -> float
    df["rating"] = pd.to_numeric(df.get("rating"), errors="coerce")
    df["reviews_count"] = pd.to_numeric(df.get("reviews_count"), errors="coerce").fillna(0).astype(int)

    # Drop rows with no price
    df = df[df["price"].notna()]

    # Remove duplicates based on link or name
    if "link" in df.columns:
        df = df.drop_duplicates(subset=["link"])
    else:
        df = df.drop_duplicates(subset=["name"])

    # Fill missing ratings with 0
    df["rating"] = df["rating"].fillna(0.0)

    # Keep only required columns in desired order
    df_out = df.loc[:, [c for c in ["name", "price", "rating", "reviews_count", "link"] if c in df.columns]]

    os.makedirs(DATA_DIR, exist_ok=True)
    df_out.to_csv(out_csv, index=False, encoding="utf-8")
    logger.info("Cleaned data saved to %s (%d rows)", out_csv, len(df_out))
    return df_out


if __name__ == "__main__":
    clean()
