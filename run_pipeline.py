"""Entry point: prepare the data for the app, from raw files to a checked database.

Needed only when the cleaned data in data/clean/ is missing (e.g. in a copy of
the project without data files). Run from the project folder, after putting
the 19 Kaggle CSV files in data/raw/:
    python run_pipeline.py

Steps:
    1. Clean the raw data              Scripts/clean_data.py
    2. Build the SQLite database        Scripts/build_database.py
    3. Check the database and queries   Scripts/queries.py
    4. Check the business logic         Scripts/metrics.py

Then start the dashboard with:
    streamlit run App.py
"""

import pandas as pd

from Scripts.build_database import CITY_NAMES, build_database
from Scripts.clean_data import clean_all
from Scripts.metrics import (
    InvestmentScenario, city_yield, classify_offer, describe_prices, gross_yield, monthly_yield,
    net_yield, payback_years, price_index, rental_tax, segment_yield,
)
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


def check_business_logic():
    """Every function in metrics.py must give the result worked out by hand."""
    # Tax: 8.5% up to 100,000 PLN; above it 8,500 + 12.5% of the rest
    assert rental_tax(0) == 0
    assert round(rental_tax(60_000), 2) == 5_100
    assert round(rental_tax(120_000), 2) == 11_000           # 8,500 + 20,000 × 12.5%

    # Gross yield: 12 × 50 PLN ÷ 10,000 PLN = 6%
    assert round(gross_yield(50, 10_000), 6) == 6.0

    # Flat for 500,000 PLN let for 3,000 PLN, 1 empty month, 2,000 PLN of costs:
    # rent 33,000, tax 2,805, net income 28,195 → net yield 5.639%, paid back in 18 years
    assert round(net_yield(500_000, 3_000, empty_months=1, yearly_costs=2_000), 3) == 5.639
    assert payback_years(500_000, 28_195) == 18
    assert payback_years(500_000, 0) is None                 # never paid back
    assert payback_years(1_000_000, 5_000) is None           # 200 years, above the limit

    assert classify_offer(8_900, 10_000) == "attractive"
    assert classify_offer(10_500, 10_000) == "fair"
    assert classify_offer(11_500, 10_000) == "expensive"

    small = pd.DataFrame({"price": [1, 2, 3, 4, 100]})
    stats = describe_prices(small, ["price"]).loc["price"]
    assert stats["mean"] == 22 and stats["median"] == 3

    # Fallback: city A, size "small" has only 2 rent offers (minimum 3 here),
    # so it gets the whole-city yield: 12 × 40 ÷ 10,000 = 4.8%
    offers = pd.DataFrame({
        "city": ["A"] * 8,
        "offer_type": ["sale"] * 3 + ["rent"] * 5,
        "size_band": ["small", "small", "big", "small", "small", "big", "big", "big"],
        "price_per_m2": [10_000, 12_000, 8_000, 50, 60, 40, 40, 40],
    })
    # Whole city A: median sale 10,000, median rent 40 → 12 × 40 ÷ 10,000 = 4.8%
    assert round(city_yield(offers).loc[0, "gross_yield"], 6) == 4.8
    segments = segment_yield(offers, min_rent_offers=3).set_index("size_band")
    assert segments.loc["small", "source"] == "whole city"
    assert round(segments.loc["small", "gross_yield"], 6) == 4.8
    assert round(segments.loc["big", "gross_yield"], 6) == 6.0  # 12 × 40 ÷ 8,000

    # Two months in city A: sale 10,000 → 12,000 per m², rent 50 → 50 per m²
    # Yield 6% → 5%; sale index 100 → 120, rent index 100 → 100
    prices = pd.DataFrame({
        "month": ["2023-11", "2023-11", "2023-12", "2023-12"],
        "city": ["A"] * 4,
        "offer_type": ["sale", "rent", "sale", "rent"],
        "price_per_m2": [10_000, 50, 12_000, 50],
    })
    yields = monthly_yield(prices).set_index("month")["gross_yield"]
    assert round(yields["2023-11"], 6) == 6.0 and round(yields["2023-12"], 6) == 5.0
    index = price_index(prices).loc["2023-12"]
    assert round(index["sale"], 6) == 120 and round(index["rent"], 6) == 100

    # The class must give the same numbers as the functions
    scenario = InvestmentScenario(500_000, 3_000, empty_months=1, yearly_costs=2_000)
    assert round(scenario.gross_yield(), 6) == 7.2
    assert round(scenario.net_yield(), 3) == 5.639
    assert scenario.payback_years() == 18
    try:
        InvestmentScenario(0, 3_000)
        raise AssertionError("A price of 0 should be refused")
    except ValueError:
        pass
    print("  all hand-worked examples give the expected results: OK")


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

    print("\nSTEP 4: checking the business logic")
    check_business_logic()

    print("\nDone. Start the app with: streamlit run App.py")


if __name__ == "__main__":
    main()
