# Rental yield in Polish cities

In which of the 15 largest Polish cities, and for which type of flat, does buying to rent give the highest yield?

Individual project for the course Python and SQL, Faculty of Economic Sciences, University of Warsaw.

**Public app:** _link added after deployment (Stage 6)_

> The app sleeps after 12 hours without visits. If you see a "wake up" button, click it and wait about a minute.

## Dataset

[Apartment Prices in Poland](https://www.kaggle.com/datasets/krzysztofjamroz/apartment-prices-in-poland) on Kaggle: monthly snapshots of sale offers (Aug 2023 to Jun 2024) and rent offers (Nov 2023 to Jun 2024) in the 15 largest Polish cities.

Download it and put all 19 CSV files (`apartments_pl_YYYY_MM.csv` and `apartments_rent_pl_YYYY_MM.csv`) in `data/raw/`.

## Project structure

| File | What it does |
| --- | --- |
| `App.py` | Streamlit dashboard: sidebar filters and six tabs (Data, Overview, Segments, Trends, Investor calculator, Conclusions) |
| `Scripts/clean_data.py` | Cleans the raw files (types, missing values, duplicates, outliers) and saves compressed cleaned files to `data/clean/` |
| `Scripts/eda.ipynb` | Exploratory analysis: distributions, missing values, outliers, correlations |
| `Scripts/build_database.py` | Creates the SQLite database with 4 linked tables and loads the cleaned data |
| `Scripts/queries.py` | The 8 SQL queries (JOINs, aggregations, CTEs, window functions) |
| `Scripts/metrics.py` | Custom business logic: yields, rental tax, net yield, payback time, rent regression |
| `Scripts/plots.py` | The 9 Seaborn/Matplotlib plots used in the app |
| `requirements.txt` | Required Python packages |

## How to run

Run every command from the project folder.

```bash
# 1. Create a virtual environment and install the packages
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Clean the raw data (needs the Kaggle files in data/raw/)
python Scripts/clean_data.py

# 3. Build the database
python Scripts/build_database.py

# 4. Start the app
streamlit run App.py
```

The app opens at http://localhost:8501.

## Recommended reading order

1. `Scripts/clean_data.py`: how the raw data is cleaned
2. `Scripts/eda.ipynb`: what the data looks like
3. `Scripts/build_database.py`: how the database is built
4. `Scripts/queries.py`: the SQL queries
5. `Scripts/metrics.py`: the yield calculations and business rules
6. `Scripts/plots.py`: the plots
7. `App.py`: how everything comes together in the dashboard
