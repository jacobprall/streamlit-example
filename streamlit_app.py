"""Engineering Metrics: a DORA dashboard over a sample deploy history.

This file only wires widgets to ``data.py`` and ``metrics.py``.
"""

import altair as alt
import pandas as pd
import streamlit as st

from data import load_deploys
from metrics import (
    KpiDeltas,
    Kpis,
    date_window,
    default_compare_windows,
    filter_deploys,
    kpi_deltas,
    kpi_summary,
    weekly_trend,
    window_problem,
)

st.set_page_config(page_title="Engineering Metrics", page_icon=":bar_chart:", layout="wide")


@st.cache_data
def get_deploys() -> pd.DataFrame:
    return load_deploys()


def format_hours(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f} h"


def format_percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def format_relative_delta(value: float | None) -> str | None:
    return None if value is None else f"{value:+.1%}"


def format_pp_delta(value: float | None) -> str | None:
    return None if value is None else f"{value * 100:+.1f} pp"


def show_kpis(kpis: Kpis, deltas: KpiDeltas | None = None) -> None:
    columns = st.columns(4)
    if deltas is not None:
        columns[0].metric(
            "Deploy frequency",
            f"{kpis.deploys_per_day:.2f} / day",
            delta=format_relative_delta(deltas.deploys_per_day),
            delta_color="normal",
        )
        columns[1].metric(
            "Lead time for changes",
            format_hours(kpis.lead_time_hours),
            delta=format_relative_delta(deltas.lead_time_hours),
            delta_color="inverse",
        )
        columns[2].metric(
            "Change failure rate",
            format_percent(kpis.change_failure_rate),
            delta=format_pp_delta(deltas.change_failure_rate),
            delta_color="inverse",
        )
        columns[3].metric(
            "Time to restore",
            format_hours(kpis.time_to_restore_hours),
            delta=format_relative_delta(deltas.time_to_restore_hours),
            delta_color="inverse",
        )
        return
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


st.title("Engineering Metrics")
st.caption("Four DORA metrics over 90 days of sample deploy data.")

all_deploys = get_deploys()

with st.sidebar:
    st.header("Filters")
    service_options = sorted(all_deploys["service"].unique())
    selected_services = st.multiselect("Services", service_options, default=service_options)
    env = st.selectbox("Environment", sorted(all_deploys["env"].unique()), index=0)
    compare = st.toggle("Compare to another window", value=False)
    if compare:
        first_day = all_deploys["deployed_at"].min().date()
        last_day = all_deploys["deployed_at"].max().date()
        primary_default, comparison_default = default_compare_windows(first_day, last_day)
        primary_range = st.date_input(
            "Primary window", value=primary_default, min_value=first_day, max_value=last_day
        )
        comparison_range = st.date_input(
            "Comparison window", value=comparison_default, min_value=first_day, max_value=last_day
        )

if not selected_services:
    st.info("Select at least one service in the sidebar.")
    st.stop()

if not compare:
    start = all_deploys["deployed_at"].min().normalize()
    end = all_deploys["deployed_at"].max().normalize() + pd.Timedelta(days=1)
    filtered = filter_deploys(all_deploys, services=selected_services, env=env, start=start, end=end)

    show_kpis(kpi_summary(filtered, start, end))
else:
    if not (
        isinstance(primary_range, (tuple, list))
        and len(primary_range) == 2
        and isinstance(comparison_range, (tuple, list))
        and len(comparison_range) == 2
    ):
        st.warning("Pick a start and end date for both windows.")
        st.stop()
    primary_window = (primary_range[0], primary_range[1])
    comparison_window = (comparison_range[0], comparison_range[1])
    problem = window_problem(primary_window, comparison_window)
    if problem is not None:
        st.warning(problem)
        st.stop()

    start, end = date_window(*primary_window)
    comparison_start, comparison_end = date_window(*comparison_window)
    filtered = filter_deploys(all_deploys, services=selected_services, env=env, start=start, end=end)
    comparison_filtered = filter_deploys(
        all_deploys, services=selected_services, env=env, start=comparison_start, end=comparison_end
    )
    primary_kpis = kpi_summary(filtered, start, end)
    comparison_kpis = kpi_summary(comparison_filtered, comparison_start, comparison_end)
    st.caption(
        f"Showing {primary_window[0]:%Y-%m-%d} to {primary_window[1]:%Y-%m-%d}, "
        f"compared with {comparison_window[0]:%Y-%m-%d} to {comparison_window[1]:%Y-%m-%d}."
    )
    show_kpis(primary_kpis, kpi_deltas(primary_kpis, comparison_kpis))

st.subheader("Weekly trend")
show_trend(weekly_trend(filtered))

with st.expander("Deploy log"):
    st.dataframe(filtered.sort_values("deployed_at", ascending=False), width="stretch")
