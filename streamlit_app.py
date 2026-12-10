import altair as alt
import pandas as pd
import streamlit as st

from spiral import (
    CHART_HEIGHT,
    CHART_WIDTH,
    DEFAULT_POINTS,
    DEFAULT_TURNS,
    MAX_POINTS,
    MAX_TURNS,
    MIN_POINTS,
    MIN_TURNS,
    POINT_COLOR,
    POINT_OPACITY,
    spiral_points,
)

"""
# Welcome to Streamlit!
"""

st.caption("Spiral demo v1")

"""
Edit `/streamlit_app.py` to customize this app to your heart's desire :heart:

If you have any questions, checkout our [documentation](https://docs.streamlit.io) and [community
forums](https://discuss.streamlit.io).

In the meantime, below is an example of what you can do with just a few lines of code:
"""


with st.echo(code_location="below"):
    total_points = st.slider(
        "Number of points in spiral",
        MIN_POINTS,
        MAX_POINTS,
        DEFAULT_POINTS,
    )
    num_turns = st.slider(
        "Number of turns in spiral",
        MIN_TURNS,
        MAX_TURNS,
        DEFAULT_TURNS,
    )
    data = spiral_points(total_points, num_turns)

    st.altair_chart(
        alt.Chart(pd.DataFrame(data), height=CHART_HEIGHT, width=CHART_WIDTH)
        .mark_circle(color=POINT_COLOR, opacity=POINT_OPACITY)
        .encode(x="x:Q", y="y:Q")
    )
