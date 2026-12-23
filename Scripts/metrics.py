"""Stage 3 library: yields, rental tax, payback time and the investment calculator.

Functions:
    describe_prices   mean, median, SD, quartiles, skewness, kurtosis per column
    segment_yield     gross yield per city and size band, with a fallback below 30 rent offers
    rental_tax        Polish flat-rate tax on private rental income
    net_yield         yield after empty months, tax and running costs
    payback_years     years until the net rent covers the purchase price
    classify_offer    attractive, fair or expensive against its group

Class:
    InvestmentScenario   one flat as an investment; used by the calculator tab in App.py

This file only defines functions and a class; nothing runs when it is imported.
"""

import pandas as pd

# TODO Stage 3
