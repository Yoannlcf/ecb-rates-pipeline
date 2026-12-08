"""
Run the whole pipeline in one command: extract both sources, load them into DuckDB,
then build the dbt models.

Usage (from the project root, with the virtual environment activated):
    python -m src.pipeline

The Streamlit dashboard also calls run_pipeline() when the database is missing
or too old, which is how the online version gets its data.
"""

from src import fetch_ecb, fetch_ecb_interest_rates, load_to_duckdb, run_dbt


def run_pipeline() -> None:
    print("== 1/4 Extract exchange rates ==")
    fetch_ecb.main()
    print("\n== 2/4 Extract ECB deposit rate ==")
    fetch_ecb_interest_rates.main()
    print("\n== 3/4 Load into DuckDB ==")
    load_to_duckdb.main()
    print("\n== 4/4 Transform with dbt (models + data tests) ==")
    run_dbt.main()


if __name__ == "__main__":
    run_pipeline()
