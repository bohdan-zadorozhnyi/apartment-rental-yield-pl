"""The 8 SQL queries of the project and the functions that run them.

Every function opens its own connection, runs one query and returns a DataFrame.

SQLite has no median function, so the queries return rows or averages, and the
medians used for yields are computed in pandas (metrics.py).

This file only defines queries and functions; nothing runs when it is imported.
"""

import sqlite3

import pandas as pd

from Scripts.build_database import DB_PATH

# Rent data starts in November 2023. Yields compare sale prices and rents from the same
# period, so the latest price of an offer is taken from this month on.
FIRST_RENT_MONTH = "2023-11"


def get_connection(db_path=DB_PATH):
    """Open a connection to the project database."""
    return sqlite3.connect(db_path)


def run_query(sql, params=()):
    """Run one query on a new connection and return the result as a DataFrame."""
    conn = get_connection()
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


# 1. Number of offers and average price per city and offer type
OFFERS_BY_CITY = """
SELECT c.display_name                 AS city,
       l.offer_type,
       COUNT(DISTINCT l.listing_id)   AS offers,
       ROUND(AVG(p.price))            AS avg_price
FROM listings AS l
JOIN cities AS c           ON c.city_id = l.city_id
JOIN price_snapshots AS p  ON p.listing_id = l.listing_id
GROUP BY c.display_name, l.offer_type
ORDER BY c.display_name, l.offer_type
"""

# 2. The latest price of every offer listed from a given month on, with its city, size band and location
#    Used for comparisons between cities: each offer counts once. Offers last seen before
#    the start month are left out, so sale prices and rents come from the same period.
LATEST_OFFERS = """
WITH latest AS (
    SELECT listing_id, MAX(month) AS month
    FROM price_snapshots
    WHERE month >= ?
    GROUP BY listing_id
)
SELECT l.listing_id,
       l.offer_type,
       c.display_name   AS city,
       s.label          AS size_band,
       l.squareMeters,
       l.rooms,
       l.centreDistance,
       l.type           AS building_type,
       l.building_age,
       l.hasParkingSpace,
       p.month,
       p.price,
       p.price_per_m2
FROM latest
JOIN price_snapshots AS p  ON p.listing_id = latest.listing_id AND p.month = latest.month
JOIN listings AS l         ON l.listing_id = p.listing_id
JOIN cities AS c           ON c.city_id = l.city_id
JOIN size_bands AS s       ON s.size_band_id = l.size_band_id
"""

# 3. Every monthly price with the city and size band of its offer
#    Used for trends: pandas computes the monthly medians from these rows.
MONTHLY_PRICES = """
SELECT p.month,
       l.offer_type,
       c.display_name   AS city,
       s.label          AS size_band,
       l.centreDistance,
       l.type           AS building_type,
       p.price,
       p.price_per_m2
FROM price_snapshots AS p
JOIN listings AS l    ON l.listing_id = p.listing_id
JOIN cities AS c      ON c.city_id = l.city_id
JOIN size_bands AS s  ON s.size_band_id = l.size_band_id
"""

# 4. Average price per m² per city, offer type and month, and the change from the previous month
MONTHLY_CHANGE = """
WITH monthly AS (
    SELECT c.display_name       AS city,
           l.offer_type,
           p.month,
           AVG(p.price_per_m2)  AS avg_price_per_m2
    FROM price_snapshots AS p
    JOIN listings AS l  ON l.listing_id = p.listing_id
    JOIN cities AS c    ON c.city_id = l.city_id
    GROUP BY c.display_name, l.offer_type, p.month
),
with_previous AS (
    SELECT city, offer_type, month, avg_price_per_m2,
           LAG(avg_price_per_m2) OVER (PARTITION BY city, offer_type ORDER BY month) AS previous_month
    FROM monthly
)
SELECT city,
       offer_type,
       month,
       ROUND(avg_price_per_m2, 1)                                            AS avg_price_per_m2,
       ROUND(100.0 * (avg_price_per_m2 - previous_month) / previous_month, 2) AS change_pct
FROM with_previous
ORDER BY city, offer_type, month
"""

# 5. Offers whose price in their last month is lower than in their first month
PRICE_CUTS = """
WITH first_and_last AS (
    SELECT listing_id, MIN(month) AS first_month, MAX(month) AS last_month
    FROM price_snapshots
    GROUP BY listing_id
    HAVING COUNT(*) > 1
)
SELECT l.listing_id,
       c.display_name   AS city,
       l.offer_type,
       f.first_month,
       f.last_month,
       first.price      AS first_price,
       last.price       AS last_price,
       ROUND(100.0 * (last.price - first.price) / first.price, 1) AS change_pct
FROM first_and_last AS f
JOIN price_snapshots AS first  ON first.listing_id = f.listing_id AND first.month = f.first_month
JOIN price_snapshots AS last   ON last.listing_id = f.listing_id AND last.month = f.last_month
JOIN listings AS l             ON l.listing_id = f.listing_id
JOIN cities AS c               ON c.city_id = l.city_id
WHERE last.price < first.price
ORDER BY change_pct
"""

# 6. Sale offers in one city priced below the average price per m² of their size band in that city
#    Same period as query 2: the latest price from the start month on.
BELOW_GROUP_AVERAGE = """
WITH latest AS (
    SELECT listing_id, MAX(month) AS month
    FROM price_snapshots
    WHERE month >= ?
    GROUP BY listing_id
),
latest_sale AS (
    SELECT l.listing_id, l.city_id, l.size_band_id, l.squareMeters, l.centreDistance,
           p.price, p.price_per_m2
    FROM latest
    JOIN price_snapshots AS p  ON p.listing_id = latest.listing_id AND p.month = latest.month
    JOIN listings AS l         ON l.listing_id = p.listing_id
    WHERE l.offer_type = 'sale'
),
group_average AS (
    SELECT city_id, size_band_id, AVG(price_per_m2) AS avg_price_per_m2
    FROM latest_sale
    GROUP BY city_id, size_band_id
)
SELECT o.listing_id,
       s.label                     AS size_band,
       o.squareMeters,
       o.centreDistance,
       o.price,
       ROUND(o.price_per_m2)       AS price_per_m2,
       ROUND(g.avg_price_per_m2)   AS group_avg_per_m2,
       ROUND(100.0 * (o.price_per_m2 - g.avg_price_per_m2) / g.avg_price_per_m2, 1) AS below_avg_pct
FROM latest_sale AS o
JOIN group_average AS g  ON g.city_id = o.city_id AND g.size_band_id = o.size_band_id
JOIN cities AS c         ON c.city_id = o.city_id
JOIN size_bands AS s     ON s.size_band_id = o.size_band_id
WHERE c.display_name = ?
  AND o.price_per_m2 < g.avg_price_per_m2
ORDER BY below_avg_pct
"""

# 7. City and size band groups with at least a given number of rent offers
GROUPS_WITH_ENOUGH_RENT_OFFERS = """
SELECT c.display_name   AS city,
       s.label          AS size_band,
       COUNT(*)         AS rent_offers
FROM listings AS l
JOIN cities AS c      ON c.city_id = l.city_id
JOIN size_bands AS s  ON s.size_band_id = l.size_band_id
WHERE l.offer_type = 'rent'
GROUP BY c.display_name, s.label
HAVING COUNT(*) >= ?
ORDER BY c.display_name, s.label
"""

# 8. Average sale price per m² with and without a parking space, per city
PARKING_PREMIUM = """
WITH by_parking AS (
    SELECT c.display_name AS city,
           AVG(CASE WHEN l.hasParkingSpace = 1 THEN p.price_per_m2 END) AS with_parking,
           AVG(CASE WHEN l.hasParkingSpace = 0 THEN p.price_per_m2 END) AS without_parking
    FROM listings AS l
    JOIN cities AS c           ON c.city_id = l.city_id
    JOIN price_snapshots AS p  ON p.listing_id = l.listing_id
    WHERE l.offer_type = 'sale'
    GROUP BY c.display_name
)
SELECT city,
       ROUND(with_parking)     AS with_parking_per_m2,
       ROUND(without_parking)  AS without_parking_per_m2,
       ROUND(100.0 * (with_parking - without_parking) / without_parking, 1) AS premium_pct
FROM by_parking
ORDER BY premium_pct DESC
"""


def offers_by_city():
    """Query 1: offers and average price per city and offer type."""
    return run_query(OFFERS_BY_CITY)


def latest_offers(start_month=FIRST_RENT_MONTH):
    """Query 2: every offer listed from start_month on, once, with its latest price."""
    return run_query(LATEST_OFFERS, params=(start_month,))


def monthly_prices():
    """Query 3: every monthly price with the city and size band of its offer."""
    return run_query(MONTHLY_PRICES)


def monthly_change():
    """Query 4: average price per m² per month and its change from the previous month."""
    return run_query(MONTHLY_CHANGE)


def price_cuts():
    """Query 5: offers whose last price is lower than their first price."""
    return run_query(PRICE_CUTS)


def below_group_average(city, start_month=FIRST_RENT_MONTH):
    """Query 6: sale offers in one city that are cheaper per m² than their size band average."""
    return run_query(BELOW_GROUP_AVERAGE, params=(start_month, city))


def groups_with_enough_rent_offers(min_offers=30):
    """Query 7: city and size band groups with at least min_offers rent offers."""
    return run_query(GROUPS_WITH_ENOUGH_RENT_OFFERS, params=(min_offers,))


def parking_premium():
    """Query 8: how much more a sale flat with a parking space costs per m², per city."""
    return run_query(PARKING_PREMIUM)
