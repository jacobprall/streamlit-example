"""Engineering Metrics: a DORA dashboard over a sample deploy history.

This file only wires widgets to ``data.py`` and ``metrics.py``.
"""

import altair as alt
import pandas as pd
import streamlit as st

from data import load_deploys
from metrics import (
    WEEKDAYS,
    DeployPatterns,
    Kpis,
    deploy_heatmap,
    deploy_patterns_summary,
    filter_deploys,
    kpi_summary,
    weekly_trend,
)

st.set_page_config(page_title="Engineering Metrics", page_icon=":bar_chart:", layout="wide")


@st.cache_data
def get_deploys() -> pd.DataFrame:
    return load_deploys()


def format_hours(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f} h"


def format_percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def show_kpis(kpis: Kpis) -> None:
    columns = st.columns(4)
    columns[0].metric("Deploy frequency", f"{kpis.deploys_per_day:.2f} / day")
    columns[1].metric("Lead time for changes", format_hours(kpis.lead_time_hours))
    columns[2].metric("Change failure rate", format_percent(kpis.change_failure_rate))
    columns[3].metric("Time to restore", format_hours(kpis.time_to_restore_hours))


def show_trend(trend: pd.DataFrame) -> None:
    left, right = st.columns(2)
    deploys_chart = (
        alt.Chart(trend)
        .mark_bar(color="#0068c9", size=22)
        .encode(x=alt.X("week:T", title="Week"), y=alt.Y("deploys:Q", title="Deploys"))
        .properties(title="Deploys per week", height=280)
    )
    failure_chart = (
        alt.Chart(trend)
        .mark_line(point=True, color="#d62728")
        .encode(
            x=alt.X("week:T", title="Week"),
            y=alt.Y("change_failure_rate:Q", title="Change failure rate", axis=alt.Axis(format="%")),
        )
        .properties(title="Change failure rate per week", height=280)
    )
    left.altair_chart(deploys_chart, width="stretch")
    right.altair_chart(failure_chart, width="stretch")


def format_patterns(p: DeployPatterns) -> str:
    busiest = f"Busiest weekday: {p.busiest_weekday or 'n/a'} ({p.busiest_weekday_deploys} deploys)."
    if p.riskiest_weekday is None:
        riskiest = "Highest change failure rate: n/a (no weekday has at least 5 deploys)."
    else:
        riskiest = (
            f"Highest change failure rate: {p.riskiest_weekday} "
            f"({format_percent(p.riskiest_weekday_failure_rate)})."
        )
    return f"{busiest} {riskiest}"


def show_deploy_patterns(deploys: pd.DataFrame) -> None:
    if deploys.empty:
        st.info("No deploys match the current filters.")
        return
    chart = (
        alt.Chart(deploy_heatmap(deploys))
        .mark_rect()
        .encode(
            x=alt.X("hour:O", title="Hour of day (UTC)"),
            y=alt.Y("weekday:O", sort=list(WEEKDAYS), title="Weekday"),
            color=alt.Color("deploys:Q", title="Deploys", scale=alt.Scale(scheme="blues")),
            tooltip=[
                alt.Tooltip("weekday:O", title="Weekday"),
                alt.Tooltip("hour:O", title="Hour (UTC)"),
                alt.Tooltip("deploys:Q", title="Deploys"),
            ],
        )
        .properties(title="Deploys by weekday and hour", height=280)
    )
    st.altair_chart(chart, width="stretch")
    st.caption(format_patterns(deploy_patterns_summary(deploys)))


st.title("Engineering Metrics")
st.caption("Four DORA metrics over 90 days of sample deploy data.")

all_deploys = get_deploys()

with st.sidebar:
    st.header("Filters")
    service_options = sorted(all_deploys["service"].unique())
    selected_services = st.multiselect("Services", service_options, default=service_options)
    env = st.selectbox("Environment", sorted(all_deploys["env"].unique()), index=0)

if not selected_services:
    st.info("Select at least one service in the sidebar.")
    st.stop()

start = all_deploys["deployed_at"].min().normalize()
end = all_deploys["deployed_at"].max().normalize() + pd.Timedelta(days=1)
filtered = filter_deploys(all_deploys, services=selected_services, env=env, start=start, end=end)

show_kpis(kpi_summary(filtered, start, end))

st.subheader("Weekly trend")
show_trend(weekly_trend(filtered))

st.subheader("Deploy patterns")
show_deploy_patterns(filtered)

with st.expander("Deploy log"):
    st.dataframe(filtered.sort_values("deployed_at", ascending=False), width="stretch")
