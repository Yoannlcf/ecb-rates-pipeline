"""
Interactive dashboard for the ECB rates pipeline.

Usage (from the project root, with the virtual environment activated):
    streamlit run streamlit_app.py

The dashboard reads the mart tables built by dbt (ecb_dbt/models/marts/).
If the DuckDB database is missing, older than MAX_DATA_AGE or has no mart tables yet,
the dashboard runs the pipeline itself (src/pipeline.py). This is how the online version, which
starts without any data, gets fresh data from the ECB API.
"""

from datetime import datetime, timedelta
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

from src.pipeline import run_pipeline
from src.run_checks import run_all_checks

DB_FILE = Path("data/ecb.duckdb")
MAX_DATA_AGE = timedelta(hours=12)

st.set_page_config(page_title="ECB Rates Dashboard", page_icon="💶", layout="wide")


def has_mart_tables() -> bool:
    """True if dbt has already built the tables the dashboard reads."""
    if not DB_FILE.exists():
        return False
    con = duckdb.connect(str(DB_FILE), read_only=True)
    try:
        found = con.execute(
            "SELECT COUNT(*) FROM duckdb_tables() WHERE table_name IN ('fct_daily_rates', 'agg_yearly_volatility')"
        ).fetchall()[0][0]
    finally:
        con.close()
    return found == 2


# --- Data refresh ------------------------------------------------------------
# @st.cache_resource(ttl="1h"): this check runs at most once per hour, shared
# by all visitors, instead of at every click.
@st.cache_resource(ttl="1h", show_spinner="Downloading the latest data from the ECB API...")
def ensure_fresh_database() -> datetime:
    """Run the pipeline if the database is missing, too old or not built by dbt yet;
    return its last update time."""
    is_missing = not DB_FILE.exists()
    is_old = not is_missing and datetime.now() - datetime.fromtimestamp(DB_FILE.stat().st_mtime) > MAX_DATA_AGE

    no_marts = not has_mart_tables()

    if is_missing or is_old or no_marts:
        try:
            run_pipeline()
        except Exception as error:  # e.g. the ECB API is down
            if is_missing or no_marts:
                raise  # no usable data at all: nothing to show
            st.warning(f"Could not refresh the data ({error}). Showing the last available version.")

    return datetime.fromtimestamp(DB_FILE.stat().st_mtime)


# --- Data access -----------------------------------------------------------
# @st.cache_data keeps the result in memory: Streamlit re-runs the whole script
# at every click, so without the cache we would query the database each time.
# ttl="1h" makes sure new data shows up after a refresh.
@st.cache_data(ttl="1h")
def run_query(query: str, params: tuple = ()) -> pd.DataFrame:
    con = duckdb.connect(str(DB_FILE), read_only=True)
    try:
        return con.execute(query, list(params)).df()
    finally:
        con.close()


@st.cache_data(ttl="1h")
def quality_report() -> list[tuple[str, int]]:
    """(check name, number of problematic rows) for each data quality check."""
    return [(name, len(problems)) for name, problems in run_all_checks()]


def line_chart(wide: pd.DataFrame, y_title: str) -> None:
    """Line chart whose y-axis fits the data (st.line_chart always starts at 0)
    and whose x-axis shows the year."""
    long = wide.reset_index().melt(id_vars="date", var_name="series", value_name="value")
    chart = (
        alt.Chart(long)
        .mark_line()
        .encode(
            x=alt.X("date:T", title=None, axis=alt.Axis(format="%b %Y")),
            y=alt.Y("value:Q", title=y_title, scale=alt.Scale(zero=False)),
            color=alt.Color("series:N", title=None),
            tooltip=[alt.Tooltip("date:T", format="%Y-%m-%d"), "series:N", alt.Tooltip("value:Q", format=".4f")],
        )
    )
    st.altair_chart(chart, width="stretch")


last_update = ensure_fresh_database()

fx = run_query("SELECT rate_date AS date, currency, rate FROM fct_daily_rates ORDER BY date")
fx["date"] = pd.to_datetime(fx["date"])


# --- Sidebar: filters ------------------------------------------------------
st.sidebar.header("Filters")

all_currencies = sorted(fx["currency"].unique())
selected = st.sidebar.multiselect("Currencies", all_currencies, default=all_currencies)

min_date, max_date = fx["date"].min().date(), fx["date"].max().date()
start, end = st.sidebar.slider(
    "Period", min_value=min_date, max_value=max_date, value=(min_date, max_date)
)

indexed = st.sidebar.toggle(
    "Index to 100 at start of period",
    value=True,
    help="Currencies have very different levels (JPY ≈ 170, GBP ≈ 0.85). "
    "Indexing them to 100 makes their evolutions comparable on one chart.",
)

# Data quality status, computed by the same checks as src/run_checks.py
st.sidebar.header("Data")
st.sidebar.caption(f"Last update: {last_update:%Y-%m-%d %H:%M}")
report = quality_report()
failed = [name for name, nb_problems in report if nb_problems > 0]
if failed:
    st.sidebar.error(f"Data quality: {len(report) - len(failed)}/{len(report)} checks passed")
    st.sidebar.caption("Failed: " + ", ".join(failed))
else:
    st.sidebar.success(f"Data quality: {len(report)}/{len(report)} checks passed")

if not selected:
    st.warning("Select at least one currency.")
    st.stop()

mask = fx["currency"].isin(selected) & fx["date"].dt.date.between(start, end)
filtered = fx[mask]


# --- Header and latest rates -----------------------------------------------
st.title("💶 ECB Exchange Rates Dashboard")
st.caption(
    "Daily euro reference rates and ECB deposit facility rate, "
    "from the ECB Data Portal. Rates are expressed as units of foreign currency per 1 euro."
)

columns = st.columns(len(selected))
for column, currency in zip(columns, selected):
    series = filtered[filtered["currency"] == currency].sort_values("date")
    if len(series) < 2:
        continue
    last, previous = series["rate"].iloc[-1], series["rate"].iloc[-2]
    column.metric(
        label=f"EUR/{currency}",
        value=f"{last:.4f}",
        delta=f"{100 * (last - previous) / previous:+.2f}% vs previous day",
        # a falling EUR/XXX rate is not "bad": it only means the other currency got stronger
        delta_color="off",
    )


# --- Chart 1: exchange rates over time ---------------------------------------
st.subheader("Exchange rates over time")

# pivot: one column per currency, one row per date
wide = filtered.pivot(index="date", columns="currency", values="rate")
if indexed:
    wide = 100 * wide / wide.bfill().iloc[0]
    st.caption("Base 100 = first day of the selected period. Above 100: the euro gained against that currency.")

line_chart(wide, "Index (base 100)" if indexed else "Units per 1 euro")


# --- Chart 2: annualised volatility --------------------------------------------
st.subheader("Annualised volatility")

# 1. Read the volatility table built by dbt (models/marts/agg_yearly_volatility.sql)
volatility = run_query("SELECT * FROM agg_yearly_volatility ORDER BY currency, year")

# 2. Keep only the currencies selected in the sidebar
volatility = volatility[volatility["currency"].isin(selected)]

# 3. Grouped bar chart: one group per year, one bar per currency.
#    The y-axis is forced to start at 0 (a volatility can never be negative)
#    and the chart is not zoomable, so it cannot be moved by accident.
volatility_chart = (
    alt.Chart(volatility)
    .mark_bar()
    .encode(
        x=alt.X("year:N", title=None),
        xOffset="currency:N",
        y=alt.Y("annual_vol_pct:Q", title="Annualised volatility (%)", scale=alt.Scale(domainMin=0)),
        color=alt.Color("currency:N", title=None),
        tooltip=["year:N", "currency:N", alt.Tooltip("annual_vol_pct:Q", title="Volatility (%)")],
    )
)
st.altair_chart(volatility_chart, width="stretch")
st.caption("Computed on full calendar years: this chart does not follow the period filter. 2026 is a partial year.")


# --- Chart 3: EUR/USD vs ECB deposit rate --------------------------------------
st.subheader("EUR/USD vs ECB deposit rate")

usd_vs_rate = run_query(
    """
    SELECT rate_date AS date, rate AS eur_usd, deposit_rate
    FROM fct_daily_rates
    WHERE currency = 'USD' AND rate_date BETWEEN ? AND ?
    ORDER BY rate_date
    """,
    (start, end),
).set_index("date")

left, right = st.columns(2)
with left:
    st.caption("EUR/USD (daily)")
    line_chart(usd_vs_rate[["eur_usd"]], "USD per 1 euro")
with right:
    st.caption("ECB deposit facility rate (%)")
    line_chart(usd_vs_rate[["deposit_rate"]], "Deposit rate (%)")

st.caption(
    "Source: ECB Data Portal (EXR and FM datasets) · "
    "Code: [github.com/Yoannlcf/ecb-rates-pipeline](https://github.com/Yoannlcf/ecb-rates-pipeline)"
)
