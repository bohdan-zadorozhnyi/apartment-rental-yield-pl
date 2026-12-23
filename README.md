# Rental yield in Polish cities

In which of the 15 largest Polish cities, and for which type of flat, does buying to rent give the highest yield?

Individual project for the course Python and SQL, Faculty of Economic Sciences, University of Warsaw.

**Public app:** _link added after deployment (Stage 6)_

> The app sleeps after 12 hours without visits. If you see a "wake up" button, click it and wait about a minute.

## Dataset

[Apartment Prices in Poland](https://www.kaggle.com/datasets/krzysztofjamroz/apartment-prices-in-poland) on Kaggle: monthly snapshots of sale offers (Aug 2023 to Jun 2024) and rent offers (Nov 2023 to Jun 2024) in the 15 largest Polish cities.

Download it and put all 19 CSV files (`apartments_pl_YYYY_MM.csv` and `apartments_rent_pl_YYYY_MM.csv`) in `data/raw/`.

## Project structure

The project has two entry points, `prepare_data.py` and `App.py`. Everything in `Scripts/` is a library: it only defines functions and a class, and nothing runs when it is imported.

| File | What it does |
| --- | --- |
| `prepare_data.py` | **Entry point 1.** Prepares the data for the app: cleaning, database, checks of the queries and the business logic. Needed only when the cleaned data in `data/clean/` is missing |
| `App.py` | **Entry point 2.** Streamlit dashboard: sidebar filters and six tabs (Data, Overview, Segments, Trends, Investor calculator, Conclusions) |
| `Scripts/clean_data.py` | Cleans the raw files (types, missing values, duplicates, outliers) and saves compressed cleaned files to `data/clean/` |
| `Scripts/eda.ipynb` | Independent EDA notebook: explains every cleaning step with its evidence (using the functions from `clean_data.py`), then explores the cleaned data: descriptive statistics, distributions, outliers, correlations and a test of the hypotheses. Needs only the raw files, writes nothing, and is saved with its outputs, so it can be read without running it |
| `Scripts/build_database.py` | Creates the SQLite database with 4 linked tables and loads the cleaned data |
| `Scripts/queries.py` | The 8 SQL queries (JOINs, GROUP BY, HAVING, CASE WHEN, CTEs, LAG) |
| `Scripts/metrics.py` | Business logic: yields, rental tax, net yield, payback time, and the `InvestmentScenario` class behind the calculator |
| `Scripts/plots.py` | The 9 Seaborn/Matplotlib plots used in the app |
| `requirements.txt` | Required Python packages |

## How to run

Run every command from the project folder.

```bash
# 1. Create a virtual environment and install the packages
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Prepare the data (needs the Kaggle files in data/raw/).
#    Only needed when data/clean/ is empty, e.g. in a copy of the project without data files.
python prepare_data.py

# 3. Start the app
streamlit run App.py
```

The app opens at http://localhost:8501. If the database `data/rental_yield.db` is missing, the app builds it from `data/clean/` on start, which takes a few seconds. The notebook `Scripts/eda.ipynb` is independent of these steps: it can be read as it is, or run again with only the raw files in `data/raw/`.

## Recommended reading order

1. `prepare_data.py`: the order of the whole process
2. `Scripts/clean_data.py`: how the raw data is cleaned
3. `Scripts/eda.ipynb`: why each cleaning step, and what the data looks like
4. `Scripts/build_database.py`: how the database is built
5. `Scripts/queries.py`: the SQL queries
6. `Scripts/metrics.py`: the yield calculations, business rules and the investment class
7. `Scripts/plots.py`: the plots
8. `App.py`: how everything comes together in the dashboard
