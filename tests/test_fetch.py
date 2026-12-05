"""
Test the extract functions WITHOUT calling the real ECB API.

The tests replace requests.get with a fake function (this is called "mocking").
Why: a test must be fast, work offline, and give the same result every time.
Here we test OUR code (cleaning the API answer), not the ECB servers.
"""

import pandas as pd
import pytest

from src import fetch_ecb, fetch_ecb_interest_rates


class FakeResponse:
    """Imitates the object returned by requests.get, with the two things our code uses."""

    def __init__(self, text: str):
        self.text = text

    def raise_for_status(self) -> None:
        pass  # a real answer with status 200: nothing to raise


# A shortened version of what the ECB API sends: many columns, only 3 of them useful to us.
EXCHANGE_RATES_CSV = """KEY,FREQ,CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE,TITLE
EXR.D.USD.EUR.SP00.A,D,USD,EUR,2024-01-02,1.0956,US dollar/Euro
EXR.D.JPY.EUR.SP00.A,D,JPY,EUR,2024-01-02,155.73,Japanese yen/Euro
"""

INTEREST_RATES_CSV = """KEY,FREQ,TIME_PERIOD,OBS_VALUE
FM.D.U2.EUR.4F.KR.DFR.LEV,D,2024-06-12,3.75
FM.D.U2.EUR.4F.KR.DFR.LEV,D,2024-06-11,4.0
FM.D.U2.EUR.4F.KR.DFR.LEV,D,2024-06-13,
"""


@pytest.fixture
def fake_api(monkeypatch):
    """Replace requests.get by a function that returns the CSV we choose."""

    def install(csv_text: str):
        def fake_get(url, params=None, timeout=None):
            return FakeResponse(csv_text)

        monkeypatch.setattr("requests.get", fake_get)

    return install


def test_exchange_rates_keep_only_three_columns(fake_api):
    fake_api(EXCHANGE_RATES_CSV)
    df = fetch_ecb.fetch_exchange_rates("D.USD+JPY.EUR.SP00.A", "2024-01-01")
    assert list(df.columns) == ["date", "currency", "rate"]
    assert len(df) == 2


def test_exchange_rates_dates_are_real_dates(fake_api):
    fake_api(EXCHANGE_RATES_CSV)
    df = fetch_ecb.fetch_exchange_rates("D.USD+JPY.EUR.SP00.A", "2024-01-01")
    assert pd.api.types.is_datetime64_any_dtype(df["date"])
    assert df.loc[df["currency"] == "USD", "rate"].iloc[0] == 1.0956


def test_interest_rates_are_cleaned_and_sorted(fake_api):
    fake_api(INTEREST_RATES_CSV)
    df = fetch_ecb_interest_rates.fetch_series("D.U2.EUR.4F.KR.DFR.LEV")
    assert list(df.columns) == ["date", "deposit_rate"]
    assert len(df) == 2  # the row without a value was dropped
    assert df["date"].is_monotonic_increasing  # oldest first
    assert df["deposit_rate"].tolist() == [4.0, 3.75]
