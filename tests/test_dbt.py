"""
Test the dbt models with a real "dbt build" on a small DuckDB database.

dbt takes a few seconds to start, so the first three tests share the same build.
"""

from datetime import datetime, timedelta, timezone

import duckdb
import pytest

from src import run_dbt


def create_raw_tables(db_file, last_rate: float) -> None:
    """EUR/USD on two days, around the ECB decision that took effect on 12 June 2024, and the key rates."""
    con = duckdb.connect(str(db_file))
    con.execute("CREATE TABLE raw_exchange_rates (date DATE, currency VARCHAR, rate DOUBLE)")
    con.execute("INSERT INTO raw_exchange_rates VALUES ('2024-06-11', 'USD', 1.0732)")
    con.execute("INSERT INTO raw_exchange_rates VALUES ('2024-06-12', 'USD', ?)", [last_rate])
    con.execute("""
        CREATE TABLE raw_interest_rates (
            date DATE, deposit_rate DOUBLE, main_refinancing_rate DOUBLE, marginal_lending_rate DOUBLE
        )
    """)
    con.execute("INSERT INTO raw_interest_rates VALUES ('2005-01-03', 1.00, NULL, 3.00)")
    con.execute("INSERT INTO raw_interest_rates VALUES ('2023-09-20', 4.00, 4.50, 4.75)")
    con.execute("INSERT INTO raw_interest_rates VALUES ('2024-06-12', 3.75, 4.25, 4.50)")
    con.close()


def read(db_file, query: str) -> list[tuple]:
    con = duckdb.connect(str(db_file), read_only=True)
    try:
        return con.execute(query).fetchall()
    finally:
        con.close()


@pytest.fixture(scope="module")
def built_db(tmp_path_factory):
    """A database built once by dbt, for all the tests that only read it."""
    db_file = tmp_path_factory.mktemp("dbt") / "ecb.duckdb"
    create_raw_tables(db_file, last_rate=1.0765)
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(run_dbt, "DB_FILE", db_file)
        run_dbt.main()
    return db_file


def test_mart_gives_the_key_rates_in_effect_each_day(built_db):
    rows = read(built_db, """
        SELECT CAST(rate_date AS VARCHAR), deposit_rate, main_refinancing_rate, marginal_lending_rate
        FROM fct_daily_rates ORDER BY rate_date
    """)
    assert rows == [
        ("2024-06-11", 4.00, 4.50, 4.75),  # still the rates of September 2023
        ("2024-06-12", 3.75, 4.25, 4.50),  # the new rates, from their first day
    ]


def test_year_with_a_single_change_has_no_volatility_yet(built_db):
    # A standard deviation needs two values. On the first trading day of January there is only
    # one: the new year must be left out until the next day, and the build must not fail.
    assert read(built_db, "SELECT * FROM agg_yearly_volatility") == []


def test_last_build_is_the_time_of_the_build(built_db):
    built_at = read(built_db, "SELECT built_at FROM last_build")[0][0]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    assert timedelta(0) <= now - built_at < timedelta(minutes=5)


def test_last_build_is_skipped_when_a_data_test_fails(monkeypatch, tmp_path):
    # EUR/USD jumps by about 10 %: the test on extreme moves fails.
    db_file = tmp_path / "ecb.duckdb"
    create_raw_tables(db_file, last_rate=1.18)
    monkeypatch.setattr(run_dbt, "DB_FILE", db_file)

    with pytest.raises(RuntimeError):
        run_dbt.main()
    tables = [name for (name,) in read(db_file, "SELECT table_name FROM duckdb_tables()")]
    assert "fct_daily_rates" in tables
    assert "last_build" not in tables
