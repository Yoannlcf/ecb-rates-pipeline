"""
Test the data quality checks themselves.

Idea: build a tiny DuckDB database in memory with data we control.
    - With clean data, every check must return 0 rows (PASS).
    - With one deliberately broken row, the matching check must return 1+ rows (FAIL).
If a check never fails, it protects nothing: these tests prove each one really works.
"""

from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest

CHECKS_DIR = Path(__file__).parent.parent / "sql" / "checks"


def run_check(con, file_name: str) -> int:
    """Run one check file and return the number of problematic rows."""
    query = (CHECKS_DIR / file_name).read_text(encoding="utf-8")
    return len(con.execute(query).fetchall())


@pytest.fixture
def con():
    """A fresh in-memory database: 10 days of clean, recent rates for 2 currencies, and 2 days of key rates."""
    con = duckdb.connect()  # no file name -> the database lives in memory only
    con.execute("CREATE TABLE raw_exchange_rates (date DATE, currency VARCHAR, rate DOUBLE)")
    today = date.today()
    for i in range(10):
        day = today - timedelta(days=i)
        con.execute("INSERT INTO raw_exchange_rates VALUES (?, 'USD', ?)", [day, 1.10 + i / 1000])
        con.execute("INSERT INTO raw_exchange_rates VALUES (?, 'JPY', ?)", [day, 160 + i / 10])

    con.execute("""
        CREATE TABLE raw_interest_rates (
            date DATE, deposit_rate DOUBLE, main_refinancing_rate DOUBLE, marginal_lending_rate DOUBLE
        )
    """)
    con.execute("INSERT INTO raw_interest_rates VALUES (current_date, 2.50, 2.65, 2.90)")
    # In 2005 the ECB used auctions: an empty main refinancing rate is normal.
    con.execute("INSERT INTO raw_interest_rates VALUES ('2005-01-03', 1.00, NULL, 3.00)")
    yield con  # the test runs here
    con.close()


ALL_CHECKS = sorted(path.name for path in CHECKS_DIR.glob("*.sql"))


def test_checks_folder_is_not_empty():
    assert len(ALL_CHECKS) == 8


@pytest.mark.parametrize("file_name", ALL_CHECKS)
def test_clean_data_passes_every_check(con, file_name):
    assert run_check(con, file_name) == 0


def test_duplicate_row_is_detected(con):
    con.execute("INSERT INTO raw_exchange_rates VALUES (current_date, 'USD', 1.10)")
    assert run_check(con, "01_no_duplicates.sql") == 1


def test_null_rate_is_detected(con):
    con.execute("INSERT INTO raw_exchange_rates VALUES (current_date, 'GBP', NULL)")
    assert run_check(con, "02_no_nulls.sql") == 1


def test_negative_rate_is_detected(con):
    con.execute("UPDATE raw_exchange_rates SET rate = -1 WHERE currency = 'USD' AND date = current_date")
    assert run_check(con, "03_positive_rates.sql") == 1


def test_missing_days_are_detected(con):
    # Remove 6 days in a row for USD: the gap between two rates becomes larger than 5 days.
    con.execute("""
        DELETE FROM raw_exchange_rates
        WHERE currency = 'USD' AND date BETWEEN current_date - 7 AND current_date - 2
    """)
    assert run_check(con, "04_no_missing_days.sql") == 1


def test_extreme_move_is_detected(con):
    # Today's JPY rate jumps by about 20 %: this is far above the 5 % threshold.
    con.execute("UPDATE raw_exchange_rates SET rate = 200 WHERE currency = 'JPY' AND date = current_date")
    assert run_check(con, "05_no_extreme_moves.sql") == 1


def test_old_data_is_detected(con):
    # Shift every date 30 days into the past: the data is no longer fresh.
    con.execute("UPDATE raw_exchange_rates SET date = date - 30")
    assert run_check(con, "06_data_is_fresh.sql") == 1


def test_missing_key_rate_is_detected(con):
    con.execute("UPDATE raw_interest_rates SET marginal_lending_rate = NULL WHERE date = current_date")
    assert run_check(con, "07_key_rates_no_nulls.sql") == 1


def test_missing_main_refinancing_rate_is_detected_outside_the_auction_years(con):
    con.execute("UPDATE raw_interest_rates SET main_refinancing_rate = NULL WHERE date = current_date")
    assert run_check(con, "07_key_rates_no_nulls.sql") == 1


def test_key_rates_in_the_wrong_order_are_detected(con):
    # The deposit rate can never be above the main refinancing rate.
    con.execute("UPDATE raw_interest_rates SET deposit_rate = 2.75 WHERE date = current_date")
    assert run_check(con, "08_key_rates_in_order.sql") == 1
