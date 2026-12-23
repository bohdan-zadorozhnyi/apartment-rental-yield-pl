"""Streamlit dashboard: where in Poland does buying a flat to rent pay best?

Run from the project folder:
    streamlit run App.py

The app reads the SQLite database built by Scripts/build_database.py. If the
database is missing but the cleaned files in data/clean/ exist, it builds the
database on start. The cleaning and the checks stay in prepare_data.py.
"""

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from Scripts import plots
from Scripts.build_database import CLEAN_DIR, DB_PATH, build_database
from Scripts.clean_data import assign_size_band
from Scripts.metrics import (
    InvestmentScenario, city_yield, classify_offer, describe_prices, monthly_yield,
    price_index, segment_yield,
)
from Scripts.queries import (
    below_group_average, groups_with_enough_rent_offers, latest_offers, monthly_change,
    monthly_prices, offers_by_city, parking_premium, price_cuts,
)

BUILDING_TYPES = {
    "blockOfFlats": "Block of flats",
    "apartmentBuilding": "Apartment building",
    "tenement": "Tenement",
    "unknown": "Unknown",
}
SIZE_BAND_ORDER = plots.SIZE_BAND_ORDER
MIN_RENT_OFFERS = 30


def show(fig):
    """Show a figure in the app and free its memory."""
    st.pyplot(fig)
    plt.close(fig)


def database_ready():
    """Make sure the database exists. Return False if there is no data to build it from."""
    if DB_PATH.exists():
        return True
    if (CLEAN_DIR / "sale.csv.gz").exists() and (CLEAN_DIR / "rent.csv.gz").exists():
        build_database()
        st.success("The database was missing and has been built from the cleaned data in data/clean/.")
        return True
    st.error(
        "No data found. Download the dataset from Kaggle (link in README.md), put the 19 CSV files "
        "in data/raw/ and run:  python prepare_data.py"
    )
    return False


def load_data():
    """Run the two main queries once per session and keep the results in session_state."""
    if "latest" not in st.session_state:
        latest = latest_offers()
        prices = monthly_prices()
        latest["building_type"] = latest["building_type"].map(BUILDING_TYPES)
        prices["building_type"] = prices["building_type"].map(BUILDING_TYPES)
        st.session_state["latest"] = latest
        st.session_state["prices"] = prices
    return st.session_state["latest"], st.session_state["prices"]


def sidebar_filters(latest, prices):
    """Draw the sidebar and return the chosen filters as a dictionary."""
    st.sidebar.header("Filters")
    all_cities = sorted(latest["city"].unique())
    cities = st.sidebar.multiselect("City", all_cities, default=all_cities)
    size_bands = st.sidebar.multiselect("Size band", SIZE_BAND_ORDER, default=SIZE_BAND_ORDER)
    building_types = st.sidebar.multiselect(
        "Building type", list(BUILDING_TYPES.values()), default=list(BUILDING_TYPES.values())
    )
    max_distance = float(round(latest["centreDistance"].max() + 0.5))
    distance = st.sidebar.slider(
        "Distance from the centre (km)", 0.0, max_distance, (0.0, max_distance), step=0.5
    )

    # Yields need both prices, and rent data starts in November 2023
    rent_months = sorted(prices.loc[prices["offer_type"] == "rent", "month"].unique())
    first_month = st.sidebar.selectbox("Trends from", rent_months, index=0)
    last_month = st.sidebar.selectbox("Trends to", rent_months, index=len(rent_months) - 1)
    if first_month > last_month:
        st.sidebar.warning("The start month is after the end month, so they were swapped.")
        first_month, last_month = last_month, first_month

    st.sidebar.caption("The filters apply to every tab except Conclusions, which always uses all the data.")
    return {
        "cities": cities, "size_bands": size_bands, "building_types": building_types,
        "distance": distance, "months": (first_month, last_month),
    }


def apply_filters(df, filters, use_months=False):
    """Keep only the rows that match the sidebar filters."""
    keep = (
        df["city"].isin(filters["cities"])
        & df["size_band"].isin(filters["size_bands"])
        & df["building_type"].isin(filters["building_types"])
        & df["centreDistance"].between(filters["distance"][0], filters["distance"][1])
    )
    if use_months:
        keep = keep & df["month"].between(filters["months"][0], filters["months"][1])
    return df[keep]


def has_both_offer_types(df):
    """Yields need sale and rent offers. Show a warning when one of them is missing."""
    if (df["offer_type"] == "sale").sum() == 0 or (df["offer_type"] == "rent").sum() == 0:
        st.warning("No sale or no rent offers match the filters. Change the filters in the sidebar.")
        return False
    return True


def data_tab(latest):
    st.subheader("Data")
    st.markdown(
        "Source: [Apartment Prices in Poland](https://www.kaggle.com/datasets/krzysztofjamroz/apartment-prices-in-poland) "
        "on Kaggle. Monthly snapshots of online offers in the 15 largest Polish cities: sale offers from "
        "August 2023 and rent offers from November 2023, both to June 2024. These are asking prices, "
        "not transaction prices. Comparisons between cities and flats use the latest price of each offer "
        "listed from November 2023 on, when rent data starts, so sale prices and rents come from the same period."
    )

    left, right = st.columns(2)
    with left:
        st.markdown("**Cleaning steps**")
        log = pd.read_csv(CLEAN_DIR / "cleaning_log.csv")
        st.dataframe(log, hide_index=True)
    with right:
        st.markdown("**Missing values in the raw data (% of rows)**")
        missing = pd.read_csv(CLEAN_DIR / "missing_before.csv")
        st.dataframe(missing.pivot(index="column", columns="offer_type", values="missing_pct").fillna(0))
    st.caption("Missing building type, material and condition became 'unknown', missing distances were "
               "filled with the city median, floor and build year stay empty where unknown.")

    st.markdown("**Offers per city (SQL query 1, all data)**")
    by_city = offers_by_city().pivot(index="city", columns="offer_type", values=["offers", "avg_price"])
    st.dataframe(by_city)

    offer_type = st.radio("Offer type", ["sale", "rent"], horizontal=True)
    selected = latest[latest["offer_type"] == offer_type]
    if len(selected) == 0:
        st.warning("No offers match the filters.")
        return

    st.markdown(f"**Descriptive statistics, {offer_type} offers (latest price of each offer from November 2023, filtered)**")
    st.dataframe(describe_prices(selected, ["price", "price_per_m2", "squareMeters"]).round(2))
    st.caption("Total prices are strongly right-skewed (mean above median), so the project uses medians.")

    if has_both_offer_types(latest):
        show(plots.plot_price_distribution(latest))
        st.caption("Sale prices per m² are spread widely and rents are right-skewed, so medians describe "
                   "a typical flat better than means.")

    # The square heatmap goes in the middle half of the page: centred, and at full page width
    # it would be much taller than the histograms
    left, middle, right = st.columns([1, 2, 1])
    with middle:
        show(plots.plot_correlations(latest, offer_type))
    st.caption("Total price follows size, but price per m² is almost unrelated to size and, across all "
               "cities together, to the distance from the centre.")


def overview_tab(latest):
    st.subheader("Overview")
    st.write("Which cities give the highest gross yield (H1)? Gross yield is twelve months of rent divided by "
             "the purchase price, both taken as medians per m² of the latest price of each offer listed from "
             "November 2023 on, when rent data starts.")
    if not has_both_offer_types(latest):
        return
    cities = city_yield(latest).dropna(subset=["gross_yield"])
    sale = latest[latest["offer_type"] == "sale"]
    rent = latest[latest["offer_type"] == "rent"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Sale offers", f"{len(sale):,}")
    col2.metric("Rent offers", f"{len(rent):,}")
    col3.metric("Median sale price per m²", f"{sale['price_per_m2'].median():,.0f} PLN")
    col4.metric("Median rent per m²", f"{rent['price_per_m2'].median():,.1f} PLN")

    if len(cities) > 0:
        col1, col2 = st.columns(2)
        col1.metric(f"Highest gross yield: {cities.iloc[0]['city']}", f"{cities.iloc[0]['gross_yield']:.2f}%")
        col2.metric(f"Lowest gross yield: {cities.iloc[-1]['city']}", f"{cities.iloc[-1]['gross_yield']:.2f}%")

    show(plots.plot_city_yield(cities))
    st.caption("Smaller and post-industrial cities (Radom, Częstochowa, Katowice) yield the most. "
               "Kraków, Gdynia and Warsaw the least.")

    show(plots.plot_price_by_city(latest))
    st.caption("Warsaw, Kraków and Gdańsk are the most expensive to buy. Rents differ between cities "
               "less than sale prices do, which is why cheaper cities yield more.")


def segments_tab(latest):
    st.subheader("Segments")
    st.write("Within a city, which flats yield the most (H2)? Yields are compared by size band, with extra "
             "SQL views on parking spaces and on offers priced below similar flats.")
    if not has_both_offer_types(latest):
        return
    min_offers = st.slider("Minimum rent offers for a group's own yield", 10, 100, MIN_RENT_OFFERS, step=5)
    segments = segment_yield(latest, min_rent_offers=min_offers)

    left, right = st.columns(2)
    with left:
        show(plots.plot_segment_yield(segments, min_offers))
        st.caption(f"Groups with fewer than {min_offers} rent offers show their whole city's yield (*). "
                   "Small flats have the highest yield in most cities.")
    with right:
        show(plots.plot_rent_vs_size(latest))
        st.caption("Rent rises with size, but more slowly than size, so small flats earn more per m².")

    st.markdown(f"**City and size band groups with at least {min_offers} rent offers (SQL query 7, all data)**")
    st.dataframe(groups_with_enough_rent_offers(min_offers), hide_index=True)

    st.markdown("**Extra price per m² for a parking space, sale offers (SQL query 8, all data)**")
    st.dataframe(parking_premium(), hide_index=True)

    st.markdown("**Sale offers cheaper per m² than the average of their size band (SQL query 6, all data)**")
    city = st.selectbox("City", sorted(latest["city"].unique()), key="below_average_city")
    cheaper = below_group_average(city)
    st.write(f"{len(cheaper):,} sale offers in {city} are below the average of their size band. The 20 cheapest:")
    st.dataframe(cheaper.head(20), hide_index=True)


def trends_tab(prices, filters):
    st.subheader("Trends")
    st.write("How did yields change over time, and did sale prices or rents drive the change (H3)? "
             "The months are set in the sidebar.")
    rent_months = prices[prices["offer_type"] == "rent"]
    if not has_both_offer_types(prices) or rent_months["month"].nunique() < 2:
        st.info("Choose at least two months with data in the sidebar to see trends.")
        return

    monthly = monthly_yield(prices)
    available = sorted(monthly["city"].unique())
    default = [city for city in ["Radom", "Katowice", "Warszawa", "Kraków"] if city in available] or available[:4]
    chosen = st.multiselect("Cities on the chart", available, default=default)
    if len(chosen) > 0:
        show(plots.plot_monthly_yield(monthly, chosen))
        by_city = monthly.pivot(index="city", columns="month", values="gross_yield")
        fell = (by_city.iloc[:, -1] < by_city.iloc[:, 0]).sum()
        st.caption(f"Gross yield fell in {fell} of {len(by_city)} cities between {by_city.columns[0]} "
                   f"and {by_city.columns[-1]}.")
    else:
        st.info("Choose at least one city.")

    first_month = filters["months"][0]
    sale_months = set(prices.loc[prices["offer_type"] == "sale", "month"])
    if first_month in sale_months and first_month in set(rent_months["month"]):
        show(plots.plot_price_index(price_index(prices, base_month=first_month)))
        st.caption("Sale prices per m² rose much faster than rents, which is why yields fell.")
    else:
        st.info(f"No sale or no rent offers in {first_month} match the filters, so the price index cannot start there.")

    st.markdown("**Average price per m² and change from the previous month (SQL query 4, all data)**")
    left, right = st.columns(2)
    city = left.selectbox("City", available, key="monthly_change_city")
    offer_type = right.radio("Offer type", ["sale", "rent"], horizontal=True, key="monthly_change_type")
    changes = monthly_change()
    st.dataframe(changes[(changes["city"] == city) & (changes["offer_type"] == offer_type)], hide_index=True)

    st.markdown("**Offers whose last price is lower than their first (SQL query 5, all data)**")
    cuts = price_cuts()
    summary = cuts.groupby(["city", "offer_type"]).agg(
        offers_with_price_cut=("listing_id", "count"), median_cut_pct=("change_pct", "median")
    ).reset_index()
    st.dataframe(summary, hide_index=True)


def calculator_tab(latest):
    st.subheader("Investor calculator")
    if not has_both_offer_types(latest):
        return
    st.write("What does one flat earn after costs? The calculator turns gross yield into net yield: rent for "
             "the months the flat is let, minus the rental tax and the owner's yearly costs. Pick a city and a "
             "flat size to see typical prices, then change any value and press Calculate.")

    left, right = st.columns(2)
    city = left.selectbox("City", sorted(latest["city"].unique()), key="calculator_city")
    size = right.number_input("Flat size (m²)", min_value=25.0, max_value=150.0, value=50.0, step=5.0)
    size_band = assign_size_band(size)

    group = latest[(latest["city"] == city) & (latest["size_band"] == size_band)]
    sale_median = group.loc[group["offer_type"] == "sale", "price_per_m2"].median()
    rent_median = group.loc[group["offer_type"] == "rent", "price_per_m2"].median()
    if pd.isna(sale_median) or pd.isna(rent_median):
        st.warning(f"No sale or no rent offers for {size_band} flats in {city} with the current filters.")
        return
    st.caption(f"Medians for {size_band} flats in {city}: {sale_median:,.0f} PLN per m² to buy, "
               f"{rent_median:,.1f} PLN per m² per month to rent.")

    with st.form("calculator"):
        col1, col2 = st.columns(2)
        price = col1.number_input("Purchase price (PLN)", min_value=0.0, value=float(round(sale_median * size, -3)), step=10_000.0)
        rent = col2.number_input("Monthly rent (PLN)", min_value=0.0, value=float(round(rent_median * size, -1)), step=100.0)
        empty_months = col1.number_input("Empty months per year", min_value=0, max_value=12, value=1)
        costs = col2.number_input("Yearly costs paid by the owner (PLN)", min_value=0.0, value=2_000.0, step=500.0)
        submitted = st.form_submit_button("Calculate")

    if submitted:
        try:
            st.session_state["scenario"] = InvestmentScenario(price, rent, empty_months, costs)
            st.session_state["scenario_size"] = size
            st.session_state["scenario_sale_median"] = sale_median
        except ValueError as error:
            st.error(str(error))
            return

    if "scenario" not in st.session_state:
        st.info("Press Calculate to see the results.")
        return

    scenario = st.session_state["scenario"]
    result = scenario.summary()
    col1, col2, col3 = st.columns(3)
    col1.metric("Gross yield", f"{result['gross_yield']:.2f}%")
    col2.metric("Net yield", f"{result['net_yield']:.2f}%")
    if result["payback_years"] is None:
        col3.metric("Payback time", "never")
    else:
        col3.metric("Payback time", f"{result['payback_years']} years")

    st.dataframe(pd.DataFrame({
        "item": ["Rent received in a year", "Rental tax (8.5% / 12.5%)", "Owner's costs", "Net income"],
        "PLN": [result["yearly_rent"], -result["yearly_tax"], -scenario.yearly_costs, result["yearly_net_income"]],
    }).round(0), hide_index=True)

    size = st.session_state["scenario_size"]
    group_median = st.session_state["scenario_sale_median"]
    label = classify_offer(scenario.price / size, group_median)
    st.info(f"At {scenario.price / size:,.0f} PLN per m², this price is **{label}** compared with the "
            f"median of {group_median:,.0f} PLN per m² for similar flats (within ±10% counts as fair).")

    # The same flat size, empty months and costs in every city, at that city's median prices
    rows = []
    for row in city_yield(latest).dropna(subset=["gross_yield"]).itertuples():
        typical = InvestmentScenario(row.sale_per_m2 * size, row.rent_per_m2 * size,
                                     scenario.empty_months, scenario.yearly_costs)
        rows.append({"city": row.city, "gross_yield": typical.gross_yield(), "net_yield": typical.net_yield()})
    title = (f"Gross and net yield of a {size:.0f} m² flat at each city's median prices\n"
             f"({scenario.empty_months} empty {'month' if scenario.empty_months == 1 else 'months'}, "
             f"{scenario.yearly_costs:,.0f} PLN costs a year)")
    show(plots.plot_gross_vs_net(pd.DataFrame(rows).set_index("city"), title=title))
    st.caption("The drop from gross to net is larger where the yield is high: empty months and tax take "
               "the same share of the rent everywhere, which is more percentage points of a high yield, and "
               "fixed yearly costs weigh more on a cheaper flat.")


def conclusions_tab(latest, prices):
    st.subheader("Conclusions")
    st.write("The answer to each research question, with the numbers behind it and the plot that shows it.")
    st.caption("Computed on all the data. The sidebar filters do not apply here.")

    cities = city_yield(latest)
    st.markdown("#### H1: smaller and post-industrial cities yield more than the largest markets - supported")
    top = ", ".join(f"{r.city} {r.gross_yield:.1f}%" for r in cities.head(3).itertuples())
    bottom = ", ".join(f"{r.city} {r.gross_yield:.1f}%" for r in cities.tail(3).itertuples())
    st.write(f"Highest: {top}. Lowest: {bottom}.")
    st.caption("Shown in 'Gross yield by city' and 'Price per m² by city' (Overview tab).")

    st.markdown("#### H2: within a city, small flats (up to 40 m²) yield more than larger flats - supported")
    segments = segment_yield(latest)
    own_yield = segments[segments["source"] != "whole city"]
    by_band = own_yield.groupby("size_band")["gross_yield"].median()[SIZE_BAND_ORDER]
    best_band = own_yield.pivot(index="city", columns="size_band", values="gross_yield").idxmax(axis=1)
    st.dataframe(by_band.round(2).rename("median gross yield over cities (%)").to_frame(), width="content")
    st.write(f"Small flats have the highest yield in {(best_band == 'up to 40 m²').sum()} of {len(best_band)} "
             f"cities. Only city and size band groups with at least {MIN_RENT_OFFERS} rent offers are compared.")
    st.caption("Shown in 'Gross yield by city and size band' and 'Monthly rent against flat size' (Segments tab).")

    st.markdown("#### H3: yields fell, mainly because sale prices rose faster than rents - supported")
    index = price_index(prices)
    yields = monthly_yield(prices).pivot(index="city", columns="month", values="gross_yield")
    fell = (yields.iloc[:, -1] < yields.iloc[:, 0]).sum()
    st.write(f"From {index.index[0]} to {index.index[-1]} the median sale price per m² changed by "
             f"{index['sale'].iloc[-1] - 100:+.1f}% and the median rent per m² by {index['rent'].iloc[-1] - 100:+.1f}%. "
             f"The gross yield fell in {fell} of {len(yields)} cities.")
    st.caption("Shown in 'Gross yield per month' and 'Median sale price and rent per m²' (Trends tab).")

    st.markdown("#### Limits of the data")
    st.markdown(
        "- Asking prices of online offers, not the prices flats were sold or let for.\n"
        "- Sale and rent offers are different flats, so yields compare groups of similar flats, not single flats.\n"
        "- Rent data covers only eight months, from November 2023 to June 2024.\n"
        "- Gross yield ignores costs and taxes. The calculator adds them for an example flat."
    )


def main():
    st.set_page_config(page_title="Rental yield in Polish cities", layout="wide")
    st.title("Rental yield in Polish cities")
    st.write("In which of the 15 largest Polish cities, and for which flats, does buying to rent give the highest yield?")

    if not database_ready():
        return
    latest, prices = load_data()
    filters = sidebar_filters(latest, prices)
    latest_filtered = apply_filters(latest, filters)
    prices_filtered = apply_filters(prices, filters, use_months=True)

    tab_data, tab_overview, tab_segments, tab_trends, tab_calculator, tab_conclusions = st.tabs(
        ["Data", "Overview", "Segments", "Trends", "Investor calculator", "Conclusions"]
    )
    with tab_data:
        data_tab(latest_filtered)
    with tab_overview:
        overview_tab(latest_filtered)
    with tab_segments:
        segments_tab(latest_filtered)
    with tab_trends:
        trends_tab(prices_filtered, filters)
    with tab_calculator:
        calculator_tab(latest_filtered)
    with tab_conclusions:
        conclusions_tab(latest, prices)


main()
