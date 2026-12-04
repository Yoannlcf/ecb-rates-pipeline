"""
Download the ECB deposit facility rate (the main ECB policy rate) and save it as a raw CSV.

The rate only changes on ECB decision dates, but the series kept here repeats the
rate in effect on every day. We download the full history so that we always know
which rate was in effect on any given day. The SQL queries use an ASOF JOIN, which
works whether the series has one value per day or only one per rate change.

Usage (from the project root, with the virtual environment activated):
    python src/fetch_ecb_interest_rates.py
"""

from io import StringIO
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://data-api.ecb.europa.eu/service/data/FM"

# The ECB publishes the deposit facility rate under two frequencies (D = daily,
# B = business days). One of them may stop being updated, so we try both and
# keep the one with the most recent observation.
CANDIDATE_KEYS = [
    "D.U2.EUR.4F.KR.DFR.LEV",
    "B.U2.EUR.4F.KR.DFR.LEV",
]

OUTPUT_FILE = Path("data/raw/ecb_interest_rates.csv")


def fetch_series(series_key: str) -> pd.DataFrame:
    """Call the ECB API for one series and return a clean DataFrame (date, deposit_rate)."""
    url = f"{BASE_URL}/{series_key}"
    response = requests.get(url, params={"format": "csvdata"}, timeout=30)
    response.raise_for_status()

    df = pd.read_csv(StringIO(response.text))
    df = df[["TIME_PERIOD", "OBS_VALUE"]].rename(
        columns={"TIME_PERIOD": "date", "OBS_VALUE": "deposit_rate"}
    )
    df["date"] = pd.to_datetime(df["date"])
    return df.dropna().sort_values("date")


def main() -> None:
    best_df, best_key = None, None

    for key in CANDIDATE_KEYS:
        try:
            df = fetch_series(key)
        except requests.HTTPError as error:
            print(f"Series {key}: not available ({error})")
            continue

        print(f"Series {key}: {len(df)} rows, last change on {df['date'].max().date()}")
        if best_df is None or df["date"].max() > best_df["date"].max():
            best_df, best_key = df, key

    if best_df is None:
        raise SystemExit("No interest rate series could be downloaded.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    best_df.to_csv(OUTPUT_FILE, index=False)

    print(f"\nKept series {best_key}. Saved {len(best_df)} rows to {OUTPUT_FILE}")
    print("Last 6 rate changes:")
    print(best_df.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
