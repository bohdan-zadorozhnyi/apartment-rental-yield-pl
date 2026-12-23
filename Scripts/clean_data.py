"""Stage 1 library: clean the raw Kaggle files.

clean_all() reads the 19 CSV files in data/raw/ (11 sale files, 8 rent files),
adds the month taken from each file name, applies one function per
cleaning decision, prints row counts before and after every step,
and writes compressed cleaned files to data/clean/:

    sale.csv.gz           cleaned sale offers, one row per offer and month
    rent.csv.gz           cleaned rent offers, one row per offer and month
    cleaning_log.csv      rows before and after every step (shown in the app)
    missing_before.csv    share of missing values per column before cleaning

This file only defines functions; nothing runs when it is imported.
It is used by run_pipeline.py and by eda.ipynb.
"""

import re
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
CLEAN_DIR = PROJECT_DIR / "data" / "clean"

# File name patterns of the Kaggle files, e.g. apartments_pl_2024_06.csv
FILE_PATTERNS = {
    "sale": "apartments_pl_*.csv",
    "rent": "apartments_rent_pl_*.csv",
}
EXPECTED_FILES = {"sale": 11, "rent": 8}

YES_NO_COLUMNS = ["hasParkingSpace", "hasBalcony", "hasElevator", "hasSecurity", "hasStorageRoom"]
UNKNOWN_CATEGORY_COLUMNS = ["condition", "buildingMaterial", "type"]
DISTANCE_COLUMNS = [
    "schoolDistance", "clinicDistance", "postOfficeDistance", "kindergartenDistance",
    "restaurantDistance", "collegeDistance", "pharmacyDistance",
]
# Columns that describe the flat, not the offer in a given month.
# They should be the same in every month an offer appears.
FLAT_COLUMNS = [
    "city", "type", "squareMeters", "rooms", "floor", "floorCount", "buildYear",
    "latitude", "longitude", "centreDistance", "poiCount", *DISTANCE_COLUMNS,
    "ownership", "buildingMaterial", "condition", *YES_NO_COLUMNS,
]
# Two rows in the same month with all of these equal are the same flat listed twice.
RELISTING_KEY = ["month", "city", "squareMeters", "rooms", "floor", "latitude", "longitude", "price"]

ELEVATOR_MIN_FLOORS = 5          # buildings with 5 or more floors are assumed to have a lift
OUTLIER_QUANTILES = (0.001, 0.999)


# ---------------------------------------------------------------- helpers

def log_step(log, offer_type, step, before, after):
    """Print how many rows a step removed and remember it for cleaning_log.csv."""
    removed = before - after
    print(f"  {step:<45} {before:>8,} -> {after:>8,}  (removed {removed:,})")
    log.append({"offer_type": offer_type, "step": step,
                "rows_before": before, "rows_after": after, "rows_removed": removed})


def month_from_filename(path):
    """Turn 'apartments_pl_2024_06.csv' into '2024-06'."""
    match = re.search(r"(\d{4})_(\d{2})\.csv$", path.name)
    if match is None:
        raise ValueError(f"No month in file name: {path.name}")
    return f"{match.group(1)}-{match.group(2)}"


# ---------------------------------------------------------------- loading

def load_raw(raw_dir, offer_type):
    """Read all monthly files of one offer type into one DataFrame with a month column."""
    files = sorted(raw_dir.glob(FILE_PATTERNS[offer_type]))
    if len(files) != EXPECTED_FILES[offer_type]:
        raise FileNotFoundError(
            f"Expected {EXPECTED_FILES[offer_type]} {offer_type} files in {raw_dir}, found {len(files)}"
        )
    frames = []
    for path in files:
        frame = pd.read_csv(path)
        frame["month"] = month_from_filename(path)
        frames.append(frame)
    df = pd.concat(frames, ignore_index=True)
    df["offer_type"] = offer_type
    return df


def missing_shares(df, offer_type):
    """Share of missing values per column, in percent (only columns with gaps)."""
    shares = (df.isna().mean() * 100).round(1)
    shares = shares[shares > 0]
    return pd.DataFrame({"offer_type": offer_type, "column": shares.index, "missing_pct": shares.values})


# ---------------------------------------------------------------- cleaning steps

def drop_part_shares(df):
    """Drop offers that sell only a share of a flat ('udział'): their price is not a flat price."""
    return df[df["ownership"] != "udział"].copy()


def make_flat_attributes_consistent(df):
    """Give every offer the flat attributes of its latest month.

    A few offers change e.g. size or coordinates between months. The database
    stores one set of attributes per offer, so the latest values are used.
    Returns the DataFrame and the number of offers that were changed.
    """
    df = df.sort_values(["id", "month"])
    latest = df.groupby("id")[FLAT_COLUMNS].transform("last")
    # An offer counts as changed if any attribute differs in any month (two missing values are equal)
    differs = (df[FLAT_COLUMNS].ne(latest) & ~(df[FLAT_COLUMNS].isna() & latest.isna())).any(axis=1)
    changed_offers = df.loc[differs, "id"].nunique()
    df[FLAT_COLUMNS] = latest
    return df.reset_index(drop=True), changed_offers


def drop_relisted_duplicates(df):
    """Drop a flat listed twice in the same month under different ids (same place, size, floor and price)."""
    return df.drop_duplicates(subset=RELISTING_KEY, keep="first").copy()


def drop_price_outliers(df):
    """Add price per m² and drop rows outside its 0.1 to 99.9 percentile."""
    df["price_per_m2"] = df["price"] / df["squareMeters"]
    low, high = df["price_per_m2"].quantile(list(OUTLIER_QUANTILES))
    return df[df["price_per_m2"].between(low, high)].copy()


def convert_yes_no(df):
    """Turn 'yes'/'no' text into True/False; missing stays missing (nullable boolean)."""
    for column in YES_NO_COLUMNS:
        df[column] = df[column].map({"yes": True, "no": False}).astype("boolean")
    return df


def impute_elevator(has_elevator, floor_count):
    """Decide a missing lift value from the number of floors in the building.

    Known values are kept. If the floor count is missing too, the answer stays unknown.
    """
    if not pd.isna(has_elevator):
        return has_elevator
    if pd.isna(floor_count):
        return pd.NA
    if floor_count >= ELEVATOR_MIN_FLOORS:
        return True
    else:
        return False


def fill_elevator(df):
    """Apply impute_elevator to every row."""
    df["hasElevator"] = pd.array(
        [impute_elevator(lift, floors) for lift, floors in zip(df["hasElevator"], df["floorCount"])],
        dtype="boolean",
    )
    return df


def fill_unknown_categories(df):
    """Fill missing condition, building material and building type with 'unknown'."""
    for column in UNKNOWN_CATEGORY_COLUMNS:
        df[column] = df[column].fillna("unknown")
    return df


def fill_distances_with_city_median(df):
    """Fill missing distances with the median of the same city (median: robust to far-away outliers)."""
    for column in DISTANCE_COLUMNS:
        city_median = df.groupby("city")[column].transform("median")
        df[column] = df[column].fillna(city_median)
    return df


def building_age_group(build_year):
    """Group the construction year into periods that matter on the Polish housing market."""
    if pd.isna(build_year):
        return "unknown"
    elif build_year < 1945:
        return "before 1945"
    elif build_year < 1990:
        return "1945-1989"
    elif build_year < 2010:
        return "1990-2009"
    else:
        return "2010 or later"


def assign_size_band(square_meters):
    """Put a flat into one of four size bands used to compare similar flats."""
    if square_meters <= 40:
        return "up to 40 m²"
    elif square_meters <= 60:
        return "40-60 m²"
    elif square_meters <= 80:
        return "60-80 m²"
    else:
        return "over 80 m²"


def add_groups(df):
    """Add the building age group and the size band columns."""
    df["building_age"] = df["buildYear"].apply(building_age_group)
    df["size_band"] = df["squareMeters"].apply(assign_size_band)
    return df


# ---------------------------------------------------------------- pipeline

def clean_offers(df, offer_type, log):
    """Run every cleaning step on one offer type and log the row counts."""
    print(f"\n{offer_type.upper()} offers")
    log_step(log, offer_type, "loaded", len(df), len(df))

    before = len(df)
    df = drop_part_shares(df)
    log_step(log, offer_type, "drop part shares ('udział')", before, len(df))

    before = len(df)
    df, changed_offers = make_flat_attributes_consistent(df)
    log_step(log, offer_type, "same flat attributes in every month", before, len(df))
    print(f"    {changed_offers:,} offers had attributes that changed between months")

    before = len(df)
    df = drop_relisted_duplicates(df)
    log_step(log, offer_type, "drop same flat listed twice in a month", before, len(df))

    before = len(df)
    df = drop_price_outliers(df)
    log_step(log, offer_type, "drop price per m² outliers (0.1-99.9 pct)", before, len(df))

    # The remaining steps fill gaps and add columns; they never remove rows.
    df = convert_yes_no(df)
    lifts_missing = df["hasElevator"].isna().sum()
    df = fill_elevator(df)
    print(f"    lift: {lifts_missing - df['hasElevator'].isna().sum():,} filled from floor count, "
          f"{df['hasElevator'].isna().sum():,} still unknown")
    df = fill_unknown_categories(df)
    df = fill_distances_with_city_median(df)
    df = add_groups(df)
    df["rooms"] = df["rooms"].astype("Int64")
    log_step(log, offer_type, "fill gaps and add groups (no rows removed)", len(df), len(df))
    return df


def check_cleaned(df, offer_type):
    """Stop with an error if the cleaned data breaks a rule from the plan."""
    key_columns = ["id", "city", "month", "price", "squareMeters", "price_per_m2",
                   "centreDistance", *DISTANCE_COLUMNS, *UNKNOWN_CATEGORY_COLUMNS]
    gaps = df[key_columns].isna().sum()
    if gaps.any():
        raise ValueError(f"{offer_type}: key columns still have gaps:\n{gaps[gaps > 0]}")
    if df.duplicated(["id", "month"]).any():
        raise ValueError(f"{offer_type}: an offer appears twice in the same month")


def clean_all():
    """Clean both offer types, save the results and return the cleaned DataFrames."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    log = []
    missing = []
    cleaned = {}
    for offer_type in ["sale", "rent"]:
        raw = load_raw(RAW_DIR, offer_type)
        missing.append(missing_shares(raw, offer_type))
        clean = clean_offers(raw, offer_type, log)
        check_cleaned(clean, offer_type)
        # mtime=0: no timestamp inside the .gz file, so an unchanged result gives an identical file for Git
        clean.to_csv(CLEAN_DIR / f"{offer_type}.csv.gz", index=False,
                     compression={"method": "gzip", "mtime": 0})
        cleaned[offer_type] = clean
        print(f"  saved {len(clean):,} rows, {clean['id'].nunique():,} offers -> data/clean/{offer_type}.csv.gz")

    pd.DataFrame(log).to_csv(CLEAN_DIR / "cleaning_log.csv", index=False)
    pd.concat(missing).to_csv(CLEAN_DIR / "missing_before.csv", index=False)
    print("\nSaved data/clean/cleaning_log.csv and data/clean/missing_before.csv")
    return cleaned
