"""
Download the three ECB key interest rates and save them as a raw CSV.

    deposit_rate           deposit facility: what banks earn on cash left overnight at the ECB
    main_refinancing_rate  main refinancing operations: what banks pay to borrow for one week
    marginal_lending_rate  marginal lending facility: what banks pay to borrow overnight

The rates only change on ECB decision dates, but the daily series repeats the rates in
effect on every day. We download the full history so that we always know which rates
were in effect on any given day. The SQL queries use an ASOF JOIN, which works whether
the series has one value per day or only one per rate change.

Usage (from the project root, with the virtual environment activated):
    python src/fetch_ecb_interest_rates.py
"""

from io import StringIO
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://data-api.ecb.europa.eu/service/data/FM"

# Code of each key rate at the ECB -> name of our column
KEY_RATES = {
    "DFR": "deposit_rate",
    "MRR_FR": "main_refinancing_rate",
    "MLFR": "marginal_lending_rate",
}

# As for the exchange rates, "+" means "or": one request returns the three rates.
# The ECB publishes them in two forms: D = one value per day, B = one value per rate
# change (the next change can appear there a few days early). One of them may stop being
# updated, so we try both and keep the one with the most recent observation.
CANDIDATE_KEYS = [
    "D.U2.EUR.4F.KR.DFR+MRR_FR+MLFR.LEV",
    "B.U2.EUR.4F.KR.DFR+MRR_FR+MLFR.LEV",
]

OUTPUT_FILE = Path("data/raw/ecb_interest_rates.csv")


def fetch_key_rates(series_key: str) -> pd.DataFrame:
    """Call the ECB API and return a clean DataFrame: one row per date, one column per key rate."""
    url = f"{BASE_URL}/{series_key}"
    # detail=dataonly: leave out the descriptive columns, which we do not use.
    params = {"format": "csvdata", "detail": "dataonly"}

    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()

    df = pd.read_csv(StringIO(response.text))

    # The API sends one row per date and per rate; pivot turns each rate into a column.
    df = df.pivot(index="TIME_PERIOD", columns="PROVIDER_FM_ID", values="OBS_VALUE")
    df = df[list(KEY_RATES)].rename(columns=KEY_RATES)
    df = df.rename_axis(index="date", columns=None).reset_index()
    df["date"] = pd.to_datetime(df["date"])

    # The main refinancing rate is allowed to be empty: from 28 June 2000 to 14 October 2008
    # the ECB lent this money through auctions, so there was no fixed rate.
    return df.dropna(subset=["deposit_rate", "marginal_lending_rate"]).sort_values("date")


def main() -> None:
    best_df, best_key = None, None

    for key in CANDIDATE_KEYS:
        try:
            df = fetch_key_rates(key)
        except requests.RequestException as error:  # error answer, timeout, no connection
            print(f"Series {key}: not available ({error})")
            continue

        print(f"Series {key}: {len(df)} rows, last observation on {df['date'].max().date()}")
        if best_df is None or df["date"].max() > best_df["date"].max():
            best_df, best_key = df, key

    if best_df is None:
        raise RuntimeError("No interest rate series could be downloaded.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    best_df.to_csv(OUTPUT_FILE, index=False)

    print(f"\nKept series {best_key}. Saved {len(best_df)} rows to {OUTPUT_FILE}")
    print("Last 6 rows:")
    print(best_df.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
