"""Build the SQLite database from the cleaned files.

build_database() creates 4 linked tables, loads the data from data/clean/
and runs a foreign key check:

    cities           one row per city
    size_bands       one row per size band
    listings         one row per offer: what does not change between months
    price_snapshots  one row per offer and month: the price, which can change

This file only defines functions; nothing runs when it is imported.
It is used by prepare_data.py, and by App.py when the database file is
missing (for example on the first start on Streamlit Community Cloud).
"""

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_DIR / "data" / "clean"
DB_PATH = PROJECT_DIR / "data" / "rental_yield.db"

# City names in the data have no Polish letters; the app shows the proper names
CITY_NAMES = {
    "bialystok": "Białystok", "bydgoszcz": "Bydgoszcz", "czestochowa": "Częstochowa",
    "gdansk": "Gdańsk", "gdynia": "Gdynia", "katowice": "Katowice", "krakow": "Kraków",
    "lodz": "Łódź", "lublin": "Lublin", "poznan": "Poznań", "radom": "Radom",
    "rzeszow": "Rzeszów", "szczecin": "Szczecin", "warszawa": "Warszawa", "wroclaw": "Wrocław",
}

# Same bands as assign_size_band() in clean_data.py: above min_m2, up to and including max_m2
SIZE_BANDS = [
    (1, "up to 40 m²", 0, 40),
    (2, "40-60 m²", 40, 60),
    (3, "60-80 m²", 60, 80),
    (4, "over 80 m²", 80, 150),
]

CREATE_TABLES = """
CREATE TABLE cities (
    city_id       INTEGER PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE,      -- name as in the data, e.g. 'krakow'
    display_name  TEXT NOT NULL              -- name shown in the app, e.g. 'Kraków'
);

CREATE TABLE size_bands (
    size_band_id  INTEGER PRIMARY KEY,
    label         TEXT NOT NULL UNIQUE,
    min_m2        REAL NOT NULL,             -- flats larger than this ...
    max_m2        REAL NOT NULL              -- ... up to and including this
);

CREATE TABLE listings (
    listing_id            TEXT PRIMARY KEY,  -- offer id from Kaggle
    offer_type            TEXT NOT NULL CHECK (offer_type IN ('sale', 'rent')),
    city_id               INTEGER NOT NULL REFERENCES cities (city_id),
    size_band_id          INTEGER NOT NULL REFERENCES size_bands (size_band_id),
    squareMeters          REAL NOT NULL,
    rooms                 INTEGER,
    floor                 INTEGER,
    floorCount            INTEGER,
    buildYear             INTEGER,
    building_age          TEXT,
    type                  TEXT,
    buildingMaterial      TEXT,
    condition             TEXT,
    ownership             TEXT,
    hasParkingSpace       INTEGER,           -- 1 = yes, 0 = no
    hasBalcony            INTEGER,
    hasElevator           INTEGER,           -- NULL = unknown
    hasSecurity           INTEGER,
    hasStorageRoom        INTEGER,
    latitude              REAL,
    longitude             REAL,
    centreDistance        REAL,
    poiCount              INTEGER,
    schoolDistance        REAL,
    clinicDistance        REAL,
    postOfficeDistance    REAL,
    kindergartenDistance  REAL,
    restaurantDistance    REAL,
    collegeDistance       REAL,
    pharmacyDistance      REAL
);

CREATE TABLE price_snapshots (
    listing_id    TEXT NOT NULL REFERENCES listings (listing_id),
    month         TEXT NOT NULL,             -- 'YYYY-MM'
    price         INTEGER NOT NULL,          -- sale price or monthly rent, PLN
    price_per_m2  REAL NOT NULL,
    PRIMARY KEY (listing_id, month)
);
"""

LISTING_COLUMNS = [
    "squareMeters", "rooms", "floor", "floorCount", "buildYear", "building_age", "type",
    "buildingMaterial", "condition", "ownership", "hasParkingSpace", "hasBalcony",
    "hasElevator", "hasSecurity", "hasStorageRoom", "latitude", "longitude", "centreDistance",
    "poiCount", "schoolDistance", "clinicDistance", "postOfficeDistance",
    "kindergartenDistance", "restaurantDistance", "collegeDistance", "pharmacyDistance",
]
YES_NO_COLUMNS = ["hasParkingSpace", "hasBalcony", "hasElevator", "hasSecurity", "hasStorageRoom"]
WHOLE_NUMBER_COLUMNS = ["rooms", "floor", "floorCount", "buildYear", "poiCount"]


def load_cleaned():
    """Read the cleaned sale and rent files into one DataFrame."""
    sale = pd.read_csv(CLEAN_DIR / "sale.csv.gz")
    rent = pd.read_csv(CLEAN_DIR / "rent.csv.gz")
    return pd.concat([sale, rent], ignore_index=True)


def make_cities():
    """One row per city, with ids 1 to 15 in alphabetical order."""
    rows = []
    for city_id, name in enumerate(sorted(CITY_NAMES), start=1):
        rows.append({"city_id": city_id, "name": name, "display_name": CITY_NAMES[name]})
    return pd.DataFrame(rows)


def make_size_bands():
    """One row per size band."""
    return pd.DataFrame(SIZE_BANDS, columns=["size_band_id", "label", "min_m2", "max_m2"])


def make_listings(offers, cities, size_bands):
    """One row per offer, with city and size band replaced by their ids."""
    # Flat attributes are the same in every month (clean_data.py makes sure), so any month will do
    listings = offers.drop_duplicates("id", keep="last").copy()
    listings = listings.merge(cities[["city_id", "name"]], left_on="city", right_on="name")
    listings = listings.merge(size_bands[["size_band_id", "label"]], left_on="size_band", right_on="label")
    listings = listings.rename(columns={"id": "listing_id"})

    # SQLite has no True/False type: store 1/0, and NULL where unknown
    for column in YES_NO_COLUMNS:
        listings[column] = listings[column].map({True: 1, False: 0, "True": 1, "False": 0}).astype("Int64")
    for column in WHOLE_NUMBER_COLUMNS:
        listings[column] = listings[column].astype("Int64")

    return listings[["listing_id", "offer_type", "city_id", "size_band_id", *LISTING_COLUMNS]]


def make_price_snapshots(offers):
    """One row per offer and month."""
    snapshots = offers.rename(columns={"id": "listing_id"})
    return snapshots[["listing_id", "month", "price", "price_per_m2"]]


def check_foreign_keys(conn):
    """Stop with an error if any row points to a parent row that does not exist."""
    problems = conn.execute("PRAGMA foreign_key_check").fetchall()
    if problems:
        raise ValueError(f"Foreign key check failed for {len(problems)} rows, e.g. {problems[:3]}")


def build_database(db_path=DB_PATH):
    """Create the database from scratch at db_path and return the number of rows per table."""
    offers = load_cleaned()
    cities = make_cities()
    size_bands = make_size_bands()
    tables = {
        "cities": cities,
        "size_bands": size_bands,
        "listings": make_listings(offers, cities, size_bands),
        "price_snapshots": make_price_snapshots(offers),
    }

    # Always start from an empty file, so the result never depends on an older database
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(CREATE_TABLES)
        # Parent tables first, so every foreign key already has its parent row
        for name, table in tables.items():
            table.to_sql(name, conn, if_exists="append", index=False)
        conn.commit()
        check_foreign_keys(conn)
        row_counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in tables}
    except Exception:
        # Do not leave a half-built database behind
        conn.close()
        db_path.unlink(missing_ok=True)
        raise
    conn.close()
    return row_counts
