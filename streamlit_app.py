"""
Interactive dashboard for the ECB rates pipeline.

Usage (from the project root, with the virtual environment activated):
    streamlit run streamlit_app.py

If the DuckDB database is missing or older than MAX_DATA_AGE, the dashboard runs
the pipeline itself (src/pipeline.py). This is how the online version, which
starts without any data, gets fresh data from the ECB API.
"""

from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from src.pipeline import run_pipeline
from src.run_checks import run_all_checks

DB_FILE = Path("data/ecb.duckdb")
MAX_DATA_AGE = timedelta(hours=12)

st.set_page_config(page_title="ECB Rates Dashboard", page_icon="💶", layout="wide")


# --- Data refresh ------------------------------------------------------------
# @st.cache_resource(ttl="1h"): this check runs at most once per hour, shared
# by all visitors, instead of at every click.
@st.cache_resource(ttl="1h", show_spinner="Downloading the latest data from the ECB API...")
def ensure_fresh_database() -> datetime:
    """Run the pipeline if the database is missing or too old; return its last update time."""
    is_missing = not DB_FILE.exists()
    is_old = not is_missing and datetime.now() - datetime.fromtimestamp(DB_FILE.stat().st_mtime) > MAX_DATA_AGE

    if is_missing or is_old:
        try:
            run_pipeline()
        except Exception as error:  # e.g. the ECB API is down
            if is_missing:
                raise  # no data at all: nothing to show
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


last_update = ensure_fresh_database()

fx = run_query("SELECT date, currency, rate FROM raw_exchange_rates ORDER BY date")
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
    )


# --- Chart 1: exchange rates over time ---------------------------------------
st.subheader("Exchange rates over time")

# pivot: one column per currency, one row per date -> the format st.line_chart expects
wide = filtered.pivot(index="date", columns="currency", values="rate")
if indexed:
    wide = 100 * wide / wide.bfill().iloc[0]
    st.caption("Base 100 = first day of the selected period. Above 100: the euro gained against that currency.")

st.line_chart(wide)


# --- Chart 2: annualised volatility --------------------------------------------
st.subheader("Annualised volatility")

# 1. Run the existing SQL file (one single place for the volatility logic)
volatility = run_query(Path("sql/05_volatility.sql").read_text(encoding="utf-8"))

# 2. Keep only the currencies selected in the sidebar
volatility = volatility[volatility["currency"].isin(selected)]

# 3. One row per year, one column per currency
volatility_wide = volatility.pivot(index="year", columns="currency", values="annual_vol_pct")

# 4. Display, bars side by side
st.bar_chart(volatility_wide, stack=False)
st.caption("Computed on full calendar years: this chart does not follow the period filter. 2026 is a partial year.")


# --- Chart 3: EUR/USD vs ECB deposit rate --------------------------------------
st.subheader("EUR/USD vs ECB deposit rate")

usd_vs_rate = run_query(
    """
    SELECT fx.date, fx.rate AS eur_usd, ir.deposit_rate
    FROM raw_exchange_rates AS fx
    ASOF JOIN raw_interest_rates AS ir ON fx.date >= ir.date
    WHERE fx.currency = 'USD' AND fx.date BETWEEN ? AND ?
    ORDER BY fx.date
    """,
    (start, end),
).set_index("date")

left, right = st.columns(2)
with left:
    st.caption("EUR/USD (daily)")
    st.line_chart(usd_vs_rate["eur_usd"])
with right:
    st.caption("ECB deposit facility rate (%)")
    st.line_chart(usd_vs_rate["deposit_rate"])

st.caption(
    "Source: ECB Data Portal (EXR and FM datasets) · "
    "Code: [github.com/Yoannlcf/ecb-rates-pipeline](https://github.com/Yoannlcf/ecb-rates-pipeline)"
)
