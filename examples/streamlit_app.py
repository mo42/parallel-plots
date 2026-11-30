"""Streamlit example for parallel-plots.

    pip install -e .            # or: pip install streamlit pandas
    streamlit run examples/streamlit_app.py
"""

import pathlib
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from streamlit_parallel_plots import parallel_plots  # noqa: E402

st.set_page_config(page_title="parallel-plots", layout="wide")
st.title("parallel-plots in Streamlit")

# Plants on a balcony: categories, sets (lists), numbers, dates, locations.
plants = pd.DataFrame(
    [
        ("Basil", "sun", "summer", ["kitchen"], 40, "2025-05-02", {"lat": 20, "lon": 78}),
        ("Mint", "shade", "summer", ["kitchen", "tea"], 50, "2024-04-20", {"lat": 45, "lon": 10}),
        ("Lavender", "sun", "summer", ["tea", "scent"], 60, "2023-04-11", {"lat": 43, "lon": 4}),
        ("Rosemary", "sun", "all year", ["kitchen"], 90, "2022-03-30", {"lat": 38, "lon": 15}),
        ("Thyme", "sun", "all year", ["kitchen", "tea"], 25, "2024-03-15", {"lat": 40, "lon": 22}),
        ("Fern", "shade", "all year", [], 70, "2021-09-01", {"lat": 50, "lon": 10}),
        ("Tomato", "sun", "summer", ["kitchen"], 150, "2025-05-15", {"lat": -10, "lon": -76}),
        ("Chives", "half shade", "spring", ["kitchen"], 30, "2023-03-20", {"lat": 50, "lon": 20}),
        ("Chamomile", "sun", "spring", ["tea"], 45, "2025-04-01", {"lat": 48, "lon": 15}),
        ("Hosta", "shade", "summer", [], 55, None, {"lat": 36, "lon": 138}),
        ("Strawberry", "half shade", "spring", ["kitchen"], 20, "2024-04-28", {"lat": 45, "lon": -95}),
        ("Jasmine", "half shade", "summer", ["scent", "tea"], 180, "2020-05-10", {"lat": 30, "lon": 90}),
    ],
    columns=["name", "light", "season", "uses", "height", "planted", "origin"],
)
plants["planted"] = pd.to_datetime(plants["planted"])

design = st.sidebar.selectbox("Design", ["hybrid", "lines", "ribbons", "bundled", "adaptive"])
color_by = st.sidebar.selectbox("Colour by", ["light", "season", "uses", None])

selected = parallel_plots(
    plants,
    design=design,
    color_by=color_by,
    noun=("plant", "plants"),
    key="plants",
)

st.subheader(f"{len(selected)} of {len(plants)} plants selected")
st.dataframe(selected, width="stretch")
