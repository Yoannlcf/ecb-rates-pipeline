"""
Test the quality gate of the pipeline: bad raw data must stop it before dbt.

The slow steps (API calls, dbt) are replaced by fake ones. The quality checks are the real
ones, run on a small DuckDB file that we fill with good or bad data.
"""

import duckdb
import pytest

from src import pipeline, run_checks


@pytest.fixture
def raw_db(monkeypatch, tmp_path):
    """A small database with clean raw tables, used by the pipeline instead of the real one."""
    db_file = tmp_path / "ecb.duckdb"
    con = duckdb.connect(str(db_file))
    con.execute("CREATE TABLE raw_exchange_rates AS SELECT current_date AS date, 'USD' AS currency, 1.10 AS rate")
    con.execute("""
        CREATE TABLE raw_interest_rates AS
        SELECT current_date AS date, 2.50 AS deposit_rate, 2.65 AS main_refinancing_rate, 2.90 AS marginal_lending_rate
    """)
    con.close()
    monkeypatch.setattr(run_checks, "DB_FILE", db_file)
    return db_file


@pytest.fixture
def dbt_runs(monkeypatch):
    """Replace the slow steps. The list receives one item each time the pipeline reaches dbt."""
    runs = []
    monkeypatch.setattr(pipeline.fetch_ecb, "main", lambda: None)
    monkeypatch.setattr(pipeline.fetch_ecb_interest_rates, "main", lambda: None)
    monkeypatch.setattr(pipeline.load_to_duckdb, "main", lambda: None)
    monkeypatch.setattr(pipeline.run_dbt, "main", lambda: runs.append("dbt"))
    return runs


def test_good_data_reaches_dbt(raw_db, dbt_runs):
    pipeline.run_pipeline()
    assert dbt_runs == ["dbt"]


def test_bad_data_stops_the_pipeline_before_dbt(raw_db, dbt_runs):
    con = duckdb.connect(str(raw_db))
    con.execute("UPDATE raw_exchange_rates SET rate = -1.10")
    con.close()

    with pytest.raises(ValueError, match="03_positive_rates.sql"):
        pipeline.run_pipeline()
    assert dbt_runs == []
