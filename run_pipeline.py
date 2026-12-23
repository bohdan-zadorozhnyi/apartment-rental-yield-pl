"""Entry point: run the whole data process, from raw files to a checked database.

Run from the project folder, after putting the 19 Kaggle CSV files in data/raw/:
    python run_pipeline.py

Steps:
    1. Clean the raw data               Scripts/clean_data.py
    2. Build the SQLite database        Scripts/build_database.py   (Stage 2)
    3. Check the database and queries   Scripts/queries.py          (Stage 2)
    4. Check the business logic         Scripts/metrics.py          (Stage 3)

Then start the dashboard with:
    streamlit run App.py
"""

from Scripts.clean_data import clean_all


def main():
    """Run every step in order; any failed check stops the pipeline with an error."""
    print("STEP 1: cleaning the raw data")
    cleaned = clean_all()
    print(f"Cleaned: {len(cleaned['sale']):,} sale rows, {len(cleaned['rent']):,} rent rows")

    # Steps 2 to 4 are added in Stages 2 and 3.


if __name__ == "__main__":
    main()
