"""The 9 Seaborn/Matplotlib plots of the dashboard.

Each function takes data (from queries.py or metrics.py), draws one figure and
returns it, so App.py can show it with st.pyplot(fig). Nothing is shown or
saved here.

    1. plot_price_distribution   histogram of price per m², sale and rent
    2. plot_price_by_city        box plot of price per m² by city
    3. plot_city_yield           bar chart of gross yield by city
    4. plot_segment_yield        heatmap of gross yield by city and size band
    5. plot_monthly_yield        line chart of gross yield per month for chosen cities
    6. plot_price_index          line chart of sale price and rent, base month = 100
    7. plot_rent_vs_size         scatter plot of monthly rent against flat size
    8. plot_gross_vs_net         grouped bars of gross and net yield by city
    9. plot_correlations         heatmap of correlations between numeric variables

This file only defines functions; nothing runs when it is imported.
"""

import matplotlib.pyplot as plt
import seaborn as sns

from Scripts.build_database import SIZE_BANDS

SOURCE = "Source: Kaggle, Apartment Prices in Poland (offers, Aug 2023 – Jun 2024)"
SIZE_BAND_ORDER = [label for _, label, _, _ in SIZE_BANDS]
OFFER_COLORS = {"sale": "tab:blue", "rent": "tab:orange"}


def add_source(fig):
    """Write the data source in the bottom-left corner of the figure."""
    fig.text(0.01, 0.005, SOURCE, fontsize=7, color="gray", ha="left", va="bottom")


def plot_price_distribution(latest):
    """1. Histogram of price per m², with sale and rent side by side (different scales)."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, offer_type, unit in [(axes[0], "sale", "PLN per m²"), (axes[1], "rent", "PLN per m² per month")]:
        values = latest.loc[latest["offer_type"] == offer_type, "price_per_m2"]
        sns.histplot(values, bins=50, ax=ax, color=OFFER_COLORS[offer_type])
        ax.axvline(values.median(), color="black", linestyle="--", linewidth=1,
                   label=f"median {values.median():,.0f}")
        ax.set_title(f"{offer_type.capitalize()} offers")
        ax.set_xlabel(unit)
        ax.set_ylabel("Number of offers")
        ax.legend()
    fig.suptitle("Price per m²")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_price_by_city(latest):
    """2. Box plot of price per m² by city, sale and rent, cities sorted by median sale price."""
    sale = latest[latest["offer_type"] == "sale"]
    order = sale.groupby("city")["price_per_m2"].median().sort_values(ascending=False).index

    fig, axes = plt.subplots(1, 2, figsize=(12, 6), sharey=True)
    for ax, offer_type, unit in [(axes[0], "sale", "PLN per m²"), (axes[1], "rent", "PLN per m² per month")]:
        data = latest[latest["offer_type"] == offer_type]
        sns.boxplot(data=data, x="price_per_m2", y="city", order=order, ax=ax,
                    color=OFFER_COLORS[offer_type], showfliers=False)
        ax.set_title(f"{offer_type.capitalize()} offers")
        ax.set_xlabel(unit)
        ax.set_ylabel("")
    fig.suptitle("Price per m² by city (outliers not shown)")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_city_yield(cities):
    """3. Bar chart of gross yield by city, highest first, with the number of rent offers."""
    data = cities.sort_values("gross_yield")
    fig, ax = plt.subplots(figsize=(9, 6))
    bars = ax.barh(data["city"], data["gross_yield"], color="forestgreen", edgecolor="black", linewidth=0.8)
    ax.bar_label(bars, labels=[f"{y:.2f}%  ({n:,} rent offers)" for y, n in zip(data["gross_yield"], data["rent_offers"])],
                 padding=3, fontsize=8)
    ax.set_xlim(0, data["gross_yield"].max() * 1.35)
    ax.set_title("Gross yield by city")
    ax.set_xlabel("Gross yield (%): 12 × median rent per m² ÷ median sale price per m²")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_segment_yield(segments, min_rent_offers=30):
    """4. Heatmap of gross yield by city and size band.

    Groups that use the whole-city yield (fewer than min_rent_offers rent offers) are marked with *.
    """
    values = segments.pivot(index="city", columns="size_band", values="gross_yield")
    sources = segments.pivot(index="city", columns="size_band", values="source")
    order = values.mean(axis=1).sort_values(ascending=False).index
    columns = [band for band in SIZE_BAND_ORDER if band in values.columns]
    values = values.loc[order, columns]
    sources = sources.loc[order, columns]

    labels = values.copy().astype(object)
    for city in values.index:
        for band in values.columns:
            if sources.loc[city, band] == "whole city":
                labels.loc[city, band] = f"{values.loc[city, band]:.1f}*"
            else:
                labels.loc[city, band] = f"{values.loc[city, band]:.1f}"

    fig, ax = plt.subplots(figsize=(8, 7))
    sns.heatmap(values, annot=labels, fmt="", cmap="Greens", ax=ax, cbar_kws={"label": "Gross yield (%)"})
    ax.set_title(f"Gross yield by city and size band\n* fewer than {min_rent_offers} rent offers: whole-city yield shown")
    ax.set_xlabel("")
    ax.set_ylabel("")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_monthly_yield(monthly, cities):
    """5. Line chart of gross yield per month, one line per chosen city."""
    fig, ax = plt.subplots(figsize=(10, 5))
    for city in cities:
        data = monthly[monthly["city"] == city].sort_values("month")
        ax.plot(data["month"], data["gross_yield"], marker="o", label=city)
    ax.set_title("Gross yield per month")
    ax.set_xlabel("Month")
    ax.set_ylabel("Gross yield (%)")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_price_index(index):
    """6. Line chart of the median sale price and rent per m², base month = 100."""
    fig, ax = plt.subplots(figsize=(10, 5))
    for offer_type, label in [("sale", "Sale price per m²"), ("rent", "Rent per m²")]:
        ax.plot(index.index, index[offer_type], marker="o", label=label, color=OFFER_COLORS[offer_type])
    ax.axhline(100, color="black", linewidth=0.8)
    ax.set_title(f"Median sale price and rent per m² ({index.index[0]} = 100)")
    ax.set_xlabel("Month")
    ax.set_ylabel("Index")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_rent_vs_size(latest):
    """7. Scatter plot of monthly rent against flat size, with the median rent per 10 m²."""
    rent = latest[latest["offer_type"] == "rent"].copy()
    rent["size_10"] = (rent["squareMeters"] // 10) * 10 + 5       # middle of each 10 m² step
    medians = rent.groupby("size_10")["price"].median()

    fig, ax = plt.subplots(figsize=(9, 5))
    sns.scatterplot(data=rent, x="squareMeters", y="price", ax=ax, s=8, alpha=0.2,
                    color=OFFER_COLORS["rent"], edgecolor=None)
    ax.plot(medians.index, medians.values, color="black", marker="o", label="median rent per 10 m²")
    ax.set_title("Monthly rent against flat size")
    ax.set_xlabel("Flat size (m²)")
    ax.set_ylabel("Monthly rent (PLN)")
    ax.legend()
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_gross_vs_net(yields, title="Gross and net yield"):
    """8. Grouped bars of gross and net yield; yields has an index of labels and both columns."""
    data = yields[["gross_yield", "net_yield"]].rename(columns={"gross_yield": "Gross", "net_yield": "Net"})
    fig, ax = plt.subplots(figsize=(11, 5))
    data.plot(kind="bar", ax=ax, color=["tab:green", "tab:gray"], rot=45)
    ax.set_title(title)
    ax.set_xlabel("")
    ax.set_ylabel("Yield (%)")
    ax.legend(title="")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig


def plot_correlations(latest, offer_type="sale"):
    """9. Heatmap of Pearson correlations between the numeric variables of one offer type."""
    columns = {"price": "Price", "price_per_m2": "Price per m²", "squareMeters": "Size",
               "rooms": "Rooms", "centreDistance": "Distance to\ncentre"}
    data = latest.loc[latest["offer_type"] == offer_type, list(columns)].rename(columns=columns)
    fig, ax = plt.subplots(figsize=(7, 6))
    sns.heatmap(data.corr(), annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, ax=ax)
    ax.tick_params(axis="x", rotation=0)
    ax.tick_params(axis="y", rotation=0)
    ax.set_title(f"Correlations between numeric variables ({offer_type} offers)")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    add_source(fig)
    return fig
