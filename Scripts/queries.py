"""The 8 SQL queries of the project, kept as text, plus a helper to run them.

1. Offers and average price per city and offer type (3-table JOIN, GROUP BY)
2. Median price per m2 by city and size band (CTE, ROW_NUMBER)
3. Yield by city and size band (sale CTE joined to rent CTE)
4. Month-to-month change in prices and rents (LAG)
5. Offers that cut their price (first and last snapshot)
6. Flats priced below their city and size median (JOIN to a CTE)
7. City and size groups with at least 30 rent offers (HAVING)
8. Price premium for a parking space (CASE WHEN in an aggregate)
"""

import sqlite3

import pandas as pd


def run_query(conn, sql, params=()):
    """Run one query and return the result as a DataFrame."""
    return pd.read_sql_query(sql, conn, params=params)


# TODO Stage 2: the 8 queries as string constants
