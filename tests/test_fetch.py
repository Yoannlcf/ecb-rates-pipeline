"""
Test the extract functions WITHOUT calling the real ECB API.

The tests replace requests.get with a fake function (this is called "mocking").
Why: a test must be fast, work offline, and give the same result every time.
Here we test OUR code (cleaning the API answer), not the ECB servers.
"""

import pandas as pd
import pytest
import requests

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

# One row per day AND per key rate. 2005-01-03 has no main refinancing rate (MRR_FR): the ECB
# used auctions at that time. 2024-06-13 has no deposit rate (DFR): an incomplete day.
KEY_RATES_CSV = """KEY,FREQ,PROVIDER_FM_ID,TIME_PERIOD,OBS_VALUE
FM.D.U2.EUR.4F.KR.DFR.LEV,D,DFR,2024-06-12,3.75
FM.D.U2.EUR.4F.KR.DFR.LEV,D,DFR,2024-06-11,4.0
FM.D.U2.EUR.4F.KR.DFR.LEV,D,DFR,2024-06-13,
FM.D.U2.EUR.4F.KR.DFR.LEV,D,DFR,2005-01-03,1.0
FM.D.U2.EUR.4F.KR.MLFR.LEV,D,MLFR,2024-06-12,4.5
FM.D.U2.EUR.4F.KR.MLFR.LEV,D,MLFR,2024-06-11,4.75
FM.D.U2.EUR.4F.KR.MLFR.LEV,D,MLFR,2024-06-13,4.5
FM.D.U2.EUR.4F.KR.MLFR.LEV,D,MLFR,2005-01-03,3.0
FM.D.U2.EUR.4F.KR.MRR_FR.LEV,D,MRR_FR,2024-06-12,4.25
FM.D.U2.EUR.4F.KR.MRR_FR.LEV,D,MRR_FR,2024-06-11,4.5
FM.D.U2.EUR.4F.KR.MRR_FR.LEV,D,MRR_FR,2024-06-13,4.25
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


def test_key_rates_have_one_row_per_day_and_one_column_per_rate(fake_api):
    fake_api(KEY_RATES_CSV)
    df = fetch_ecb_interest_rates.fetch_key_rates("D.U2.EUR.4F.KR.DFR+MRR_FR+MLFR.LEV")
    assert list(df.columns) == ["date", "deposit_rate", "main_refinancing_rate", "marginal_lending_rate"]
    assert df["date"].is_monotonic_increasing  # oldest first
    last_day = df.iloc[-1]
    assert last_day["date"] == pd.Timestamp("2024-06-12")  # the incomplete day was dropped
    assert last_day["deposit_rate"] == 3.75
    assert last_day["main_refinancing_rate"] == 4.25
    assert last_day["marginal_lending_rate"] == 4.5


def test_day_without_main_refinancing_rate_is_kept(fake_api):
    fake_api(KEY_RATES_CSV)
    df = fetch_ecb_interest_rates.fetch_key_rates("D.U2.EUR.4F.KR.DFR+MRR_FR+MLFR.LEV")
    first_day = df.iloc[0]
    assert first_day["date"] == pd.Timestamp("2005-01-03")
    assert first_day["deposit_rate"] == 1.0
    assert pd.isna(first_day["main_refinancing_rate"])


def test_a_slow_series_does_not_stop_the_other_one(monkeypatch, tmp_path):
    # The daily series times out, the other one answers: its data must be saved.
    def fake_get(url, params=None, timeout=None):
        if "/D.U2" in url:
            raise requests.Timeout("no answer from the ECB")
        return FakeResponse(KEY_RATES_CSV)

    monkeypatch.setattr("requests.get", fake_get)
    monkeypatch.chdir(tmp_path)  # the script writes in data/raw/: use an empty folder
    fetch_ecb_interest_rates.main()
    saved = pd.read_csv(tmp_path / "data" / "raw" / "ecb_interest_rates.csv")
    assert saved["deposit_rate"].tolist() == [1.0, 4.0, 3.75]


def test_error_is_raised_when_no_series_answers(monkeypatch, tmp_path):
    # RuntimeError and not SystemExit: Prefect retries a task on errors, not when the program exits.
    def fake_get(url, params=None, timeout=None):
        raise requests.Timeout("no answer from the ECB")

    monkeypatch.setattr("requests.get", fake_get)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeError):
        fetch_ecb_interest_rates.main()
