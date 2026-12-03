"""
First step of the pipeline: download EUR exchange rates from the ECB Data Portal API
and save them as a raw CSV file.

Usage (from the project root, with the virtual environment activated):
    python src/fetch_ecb.py
"""

from io import StringIO
from pathlib import Path

import pandas as pd
import requests

# --- Settings -------------------------------------------------------------
# Series key for the EXR dataset: FREQ.CURRENCY.CURRENCY_DENOM.EXR_TYPE.EXR_SUFFIX
#   D        -> daily
#   USD+GBP+JPY -> several currencies at once ("+" means "or")
#   EUR      -> against the euro
#   SP00.A   -> spot reference rate, average
SERIES_KEY = "D.USD+GBP+JPY+CHF.EUR.SP00.A"
START_PERIOD = "2024-01-01"

BASE_URL = "https://data-api.ecb.europa.eu/service/data/EXR"
OUTPUT_FILE = Path("data/raw/ecb_exchange_rates.csv")


def fetch_exchange_rates(series_key: str, start_period: str) -> pd.DataFrame:
    """Call the ECB API and return the observations as a DataFrame."""
    url = f"{BASE_URL}/{series_key}"
    params = {"format": "csvdata", "startPeriod": start_period}

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()  # stop with a clear error if the API answers 4xx/5xx

    df = pd.read_csv(StringIO(response.text))

    # The API returns many metadata columns; keep only what we need.
    df = df[["TIME_PERIOD", "CURRENCY", "OBS_VALUE"]].rename(
        columns={"TIME_PERIOD": "date", "CURRENCY": "currency", "OBS_VALUE": "rate"}
    )
    df["date"] = pd.to_datetime(df["date"])
    return df


def main() -> None:
    df = fetch_exchange_rates(SERIES_KEY, START_PERIOD)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False)

    print(f"Saved {len(df)} rows to {OUTPUT_FILE}")
    print(df.tail(6))


if __name__ == "__main__":
    main()
