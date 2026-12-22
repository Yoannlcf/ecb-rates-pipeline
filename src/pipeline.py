"""
Run the whole pipeline in one command: extract both sources, load them into DuckDB,
check the raw data, then build the dbt models.

Usage (from the project root, with the virtual environment activated):
    python -m src.pipeline

This version does not need Prefect. The Streamlit dashboard calls run_pipeline()
when it cannot use the database published by the daily run (see src/refresh.py).
"""

from src import fetch_ecb, fetch_ecb_interest_rates, load_to_duckdb, run_checks, run_dbt


def run_pipeline() -> None:
    print("== 1/5 Extract exchange rates ==")
    fetch_ecb.main()
    print("\n== 2/5 Extract ECB key interest rates ==")
    fetch_ecb_interest_rates.main()
    print("\n== 3/5 Load into DuckDB ==")
    load_to_duckdb.main()
    print("\n== 4/5 Check the raw data ==")
    run_checks.stop_if_a_check_fails()
    print("\n== 5/5 Transform with dbt (models + data tests) ==")
    run_dbt.main()


if __name__ == "__main__":
    run_pipeline()
