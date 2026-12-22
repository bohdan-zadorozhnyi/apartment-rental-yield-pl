"""Step 2: build the SQLite database from the cleaned files.

Creates 4 linked tables (cities, size_bands, listings, price_snapshots)
with primary and foreign keys, loads the data from data/clean/,
adds indexes and runs a foreign key check.

Run from the project folder:
    python Scripts/build_database.py
App.py also calls build_database() when the database file is missing,
for example on the first start on Streamlit Community Cloud.
"""

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_DIR / "data" / "clean"
DB_PATH = PROJECT_DIR / "data" / "rental_yield.db"


def build_database(db_path=DB_PATH):
    """Create the database from scratch at db_path."""
    # TODO Stage 2


if __name__ == "__main__":
    build_database()
