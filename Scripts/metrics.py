"""Yields, rental tax, payback time and the investment calculator.

The yield functions take DataFrames returned by queries.py (latest_offers()
or monthly_prices()). Gross yield is always computed from medians of price
per m², because prices are strongly skewed.

Functions:
    describe_prices          mean, median, SD, quartiles, skewness, kurtosis per column
    gross_yield              12 × monthly rent per m² ÷ sale price per m², in %
    city_yield               gross yield per city
    segment_yield            gross yield per city and size band,
                             falling back to the whole city below a minimum of rent offers
    monthly_yield            gross yield per city and month
    price_index              median sale price and rent per m² per month, base month = 100
    rental_tax               flat-rate tax on private rental income in Poland
    net_yield                yield after empty months, tax and running costs
    payback_years            years until the net rent covers the purchase price
    classify_offer           attractive, fair or expensive compared with its group

Class:
    InvestmentScenario       one flat as an investment, used by the calculator in App.py

This file only defines functions and a class; nothing runs when it is imported.
"""

import pandas as pd

MIN_RENT_OFFERS = 30            # smaller groups fall back to the whole city
TAX_THRESHOLD = 100_000         # PLN of rent received in a year
TAX_RATE_LOW = 0.085            # up to the threshold
TAX_RATE_HIGH = 0.125           # on the part above the threshold
MAX_PAYBACK_YEARS = 100


def describe_prices(df, columns):
    """Mean, median, SD, quartiles, skewness and kurtosis for each column."""
    rows = []
    for column in columns:
        values = df[column].dropna()
        rows.append({
            "column": column,
            "count": len(values),
            "mean": values.mean(),
            "median": values.median(),
            "std": values.std(),
            "q1": values.quantile(0.25),
            "q3": values.quantile(0.75),
            "skewness": values.skew(),
            "kurtosis": values.kurt(),
        })
    return pd.DataFrame(rows).set_index("column")


def gross_yield(rent_per_m2, sale_price_per_m2):
    """Gross rental yield in %: a year of rent divided by the purchase price."""
    return 12 * rent_per_m2 / sale_price_per_m2 * 100


def city_yield(latest):
    """Gross yield per city, from the latest price of every offer, sorted from highest."""
    sale = latest[latest["offer_type"] == "sale"].groupby("city")["price_per_m2"]
    rent = latest[latest["offer_type"] == "rent"].groupby("city")["price_per_m2"]
    result = pd.DataFrame({
        "sale_per_m2": sale.median(),
        "rent_per_m2": rent.median(),
        "sale_offers": sale.count(),
        "rent_offers": rent.count(),
    })
    result["gross_yield"] = gross_yield(result["rent_per_m2"], result["sale_per_m2"])
    return result.sort_values("gross_yield", ascending=False).reset_index()


def segment_yield(latest, group_column="size_band", min_rent_offers=MIN_RENT_OFFERS):
    """Gross yield per city and group (e.g. size band).

    A group with fewer than min_rent_offers rent offers gets the yield of its
    whole city instead, so that a handful of offers cannot produce an extreme value.
    """
    whole_city = city_yield(latest).set_index("city")["gross_yield"]
    sale = latest[latest["offer_type"] == "sale"].groupby(["city", group_column])["price_per_m2"].median()
    rent = latest[latest["offer_type"] == "rent"].groupby(["city", group_column])["price_per_m2"]
    rent_median = rent.median()
    rent_count = rent.count()

    rows = []
    for (city, group), sale_per_m2 in sale.items():
        if (city, group) in rent_count.index:
            offers = rent_count[(city, group)]
        else:
            offers = 0

        if offers >= min_rent_offers:
            value = gross_yield(rent_median[(city, group)], sale_per_m2)
            source = group_column
        else:
            value = whole_city[city]
            source = "whole city"

        rows.append({"city": city, group_column: group, "rent_offers": offers,
                     "gross_yield": value, "source": source})
    return pd.DataFrame(rows)


def monthly_yield(prices):
    """Gross yield per city and month, from every monthly price (query 3)."""
    medians = prices.groupby(["month", "city", "offer_type"])["price_per_m2"].median().unstack("offer_type")
    medians = medians.dropna()          # months without rent data
    medians["gross_yield"] = gross_yield(medians["rent"], medians["sale"])
    return medians.reset_index()[["month", "city", "gross_yield"]]


def price_index(prices, base_month="2023-11"):
    """Median sale price and rent per m² per month, as an index with base_month = 100."""
    medians = prices.groupby(["month", "offer_type"])["price_per_m2"].median().unstack("offer_type")
    medians = medians.loc[medians.index >= base_month].dropna()
    return medians / medians.loc[base_month] * 100


def rental_tax(yearly_rent):
    """Flat-rate tax on private rental income: 8.5% up to 100,000 PLN a year, 12.5% above.

    The tax is paid on rent received; running costs cannot be deducted.
    """
    if yearly_rent <= 0:
        return 0.0
    elif yearly_rent <= TAX_THRESHOLD:
        return yearly_rent * TAX_RATE_LOW
    else:
        return TAX_THRESHOLD * TAX_RATE_LOW + (yearly_rent - TAX_THRESHOLD) * TAX_RATE_HIGH


def net_yield(price, monthly_rent, empty_months=1, yearly_costs=0):
    """Net yield in %: rent for the months the flat is let, minus tax and costs, divided by the price."""
    if price <= 0:
        raise ValueError("The price must be greater than 0.")
    if empty_months < 0 or empty_months > 12:
        raise ValueError("Empty months must be between 0 and 12.")
    yearly_rent = monthly_rent * (12 - empty_months)
    net_income = yearly_rent - rental_tax(yearly_rent) - yearly_costs
    return net_income / price * 100


def payback_years(price, yearly_net_income, max_years=MAX_PAYBACK_YEARS):
    """Number of full years until the net rent adds up to the price, or None if it never does."""
    if yearly_net_income <= 0:
        return None
    years = 0
    total = 0
    while total < price:
        years += 1
        total += yearly_net_income
        if years >= max_years and total < price:
            return None
    return years


def classify_offer(price_per_m2, group_median, margin=0.10):
    """Label an offer compared with the median of similar flats (+-10% counts as fair)."""
    if price_per_m2 < group_median * (1 - margin):
        return "attractive"
    elif price_per_m2 > group_median * (1 + margin):
        return "expensive"
    else:
        return "fair"


class InvestmentScenario:
    """One flat bought to rent out: the price, the rent and the costs of the investor.

    The calculations use the functions above, so the class and the rest of the
    project always give the same numbers.
    """

    def __init__(self, price, monthly_rent, empty_months=1, yearly_costs=0):
        if price <= 0:
            raise ValueError("The price must be greater than 0.")
        if monthly_rent < 0:
            raise ValueError("The rent cannot be negative.")
        if empty_months < 0 or empty_months > 12:
            raise ValueError("Empty months must be between 0 and 12.")
        if yearly_costs < 0:
            raise ValueError("Costs cannot be negative.")
        self.price = price
        self.monthly_rent = monthly_rent
        self.empty_months = empty_months
        self.yearly_costs = yearly_costs

    def yearly_rent(self):
        """Rent received in a year, for the months the flat is let."""
        return self.monthly_rent * (12 - self.empty_months)

    def yearly_tax(self):
        """Tax on the rent received in a year."""
        return rental_tax(self.yearly_rent())

    def yearly_net_income(self):
        """Rent received minus tax and running costs."""
        return self.yearly_rent() - self.yearly_tax() - self.yearly_costs

    def gross_yield(self):
        """Gross yield in %: twelve months of rent divided by the price."""
        return 12 * self.monthly_rent / self.price * 100

    def net_yield(self):
        """Net yield in %, after empty months, tax and costs."""
        return net_yield(self.price, self.monthly_rent, self.empty_months, self.yearly_costs)

    def payback_years(self):
        """Years until the net income covers the price, or None if it never does."""
        return payback_years(self.price, self.yearly_net_income())

    def summary(self):
        """All results in one dictionary, for display in the app."""
        return {
            "gross_yield": self.gross_yield(),
            "net_yield": self.net_yield(),
            "yearly_rent": self.yearly_rent(),
            "yearly_tax": self.yearly_tax(),
            "yearly_net_income": self.yearly_net_income(),
            "payback_years": self.payback_years(),
        }

    def __repr__(self):
        return (f"InvestmentScenario(price={self.price}, monthly_rent={self.monthly_rent}, "
                f"empty_months={self.empty_months}, yearly_costs={self.yearly_costs})")
