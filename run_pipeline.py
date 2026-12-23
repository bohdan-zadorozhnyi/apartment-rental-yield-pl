"""Entry point: prepare the data for the app, from raw files to a checked database.

Needed only when the cleaned data in data/clean/ is missing (e.g. when starting
from a copy of the project without data files). Run from the project folder, after putting the 19 Kaggle
CSV files in data/raw/:
    python run_pipeline.py

Steps:
    1. Clean the raw data              Scripts/clean_data.py
    2. Build the SQLite database        Scripts/build_database.py
    3. Check the database and queries   Scripts/queries.py
    4. Check the business logic         Scripts/metrics.py          (Stage 3)

Then start the dashboard with:
    streamlit run App.py
"""

import pandas as pd

from Scripts.build_database import CITY_NAMES, build_database
from Scripts.clean_data import clean_all
from Scripts.queries import offers_by_city


def check_row_counts(row_counts, cleaned):
    """The database must hold exactly the cleaned offers and monthly prices."""
    all_rows = pd.concat([cleaned["sale"], cleaned["rent"]])
    expected = {
        "cities": all_rows["city"].nunique(),
        "listings": all_rows["id"].nunique(),
        "price_snapshots": len(all_rows),
    }
    for table, count in expected.items():
        if row_counts[table] != count:
            raise ValueError(f"{table}: {row_counts[table]:,} rows in the database, {count:,} expected")
    print("  row counts match the cleaned data: OK")


def check_query_1(cleaned):
    """Query 1 (offers and average price per city and offer type) must give the same numbers as pandas."""
    all_rows = pd.concat([cleaned["sale"], cleaned["rent"]])
    all_rows["city"] = all_rows["city"].map(CITY_NAMES)
    in_pandas = all_rows.groupby(["city", "offer_type"]).agg(
        offers=("id", "nunique"), avg_price=("price", "mean")
    )
    in_pandas["avg_price"] = in_pandas["avg_price"].round()

    in_sql = offers_by_city().set_index(["city", "offer_type"])
    compared = in_sql.merge(in_pandas, left_index=True, right_index=True, suffixes=("_sql", "_pandas"))
    if len(compared) != len(in_pandas):
        raise ValueError("Query 1 and pandas have different city and offer type groups")
    for column in ["offers", "avg_price"]:
        different = compared[compared[f"{column}_sql"] != compared[f"{column}_pandas"]]
        if len(different) > 0:
            raise ValueError(f"Query 1 and pandas differ in {column}:\n{different}")
    print(f"  query 1 matches pandas (offers and average price for {len(compared)} groups): OK")


def main():
    """Run every step in order; any failed check stops the pipeline with an error."""
    print("STEP 1: cleaning the raw data")
    cleaned = clean_all()

    print("\nSTEP 2: building the database")
    row_counts = build_database()
    for table, count in row_counts.items():
        print(f"  {table:<16} {count:>8,} rows")

    print("\nSTEP 3: checking the database and the queries")
    check_row_counts(row_counts, cleaned)
    check_query_1(cleaned)

    # Step 4 is added in Stage 3.
    print("\nDone. Start the app with: streamlit run App.py")


if __name__ == "__main__":
    main()
