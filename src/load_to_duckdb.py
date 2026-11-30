"""
Second step of the pipeline: load the raw CSV into a local DuckDB database.

Usage (from the project root, with the virtual environment activated):
    python src/load_to_duckdb.py
"""

from pathlib import Path

import duckdb

RAW_FILE = Path("data/raw/ecb_exchange_rates.csv")
DB_FILE = Path("data/ecb.duckdb")


def main() -> None:
    if not RAW_FILE.exists():
        raise SystemExit(f"{RAW_FILE} not found. Run src/fetch_ecb.py first.")

    # Opening a connection creates the database file if it does not exist yet.
    con = duckdb.connect(str(DB_FILE))

    # DuckDB reads the CSV directly and guesses the column types (DATE, VARCHAR, DOUBLE).
    # CREATE OR REPLACE makes the script safe to run again: the table is rebuilt each time.
    con.execute(
        "CREATE OR REPLACE TABLE raw_exchange_rates AS SELECT * FROM read_csv(?)",
        [str(RAW_FILE)],
    )

    # fetchall() returns a list of rows: [(2226,)] -> first row, first column.
    row_count = con.execute("SELECT COUNT(*) FROM raw_exchange_rates").fetchall()[0][0]
    print(f"Loaded {row_count} rows into table raw_exchange_rates ({DB_FILE})")

    print("\nColumns and detected types:")
    con.sql("DESCRIBE raw_exchange_rates").show()

    con.close()


if __name__ == "__main__":
    main()
