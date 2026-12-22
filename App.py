"""Streamlit dashboard: where in Poland does buying a flat to rent pay best?

Run from the project folder:
    streamlit run App.py
"""

import streamlit as st

st.set_page_config(page_title="Rental yield in Polish cities", layout="wide")
st.title("Rental yield in Polish cities")

# TODO Stage 5: sidebar filters
tab_data, tab_overview, tab_segments, tab_trends, tab_calculator, tab_conclusions = st.tabs(
    ["Data", "Overview", "Segments", "Trends", "Investor calculator", "Conclusions"]
)

with tab_data:
    st.info("Coming in Stage 5.")
