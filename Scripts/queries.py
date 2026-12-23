"""Stage 2 library: the 8 SQL queries of the project, plus a helper to run them.

1. Offers and average price per city and offer type (3-table JOIN, GROUP BY)
2. Latest price of each offer with its city, size band and distance (CTE with MAX, JOIN)
3. Offers and average price per m2 per city, size band and offer type (4-table JOIN, GROUP BY)
4. Month-to-month change in the average price per m2 (CTE, LAG ... OVER)
5. Offers that cut their price, and by how much (CTE with first and last month, two JOINs)
6. Offers priced below the average of their city and size band (JOIN to a CTE, WHERE)
7. City and size groups with at least 30 rent offers (GROUP BY, HAVING)
8. Price premium for a parking space (CASE WHEN inside AVG)

SQLite has no median function, so medians are computed in pandas (metrics.py)
from the rows returned by query 2.

This file only defines queries and functions; nothing runs when it is imported.
"""

import pandas as pd


def run_query(conn, sql, params=()):
    """Run one query and return the result as a DataFrame."""
    return pd.read_sql_query(sql, conn, params=params)


# TODO Stage 2: the 8 queries as string constants
