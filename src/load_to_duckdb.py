"""
Load the raw CSV files into a local DuckDB database.

    data/raw/ecb_exchange_rates.csv -> table raw_exchange_rates
    data/raw/ecb_interest_rates.csv -> table raw_interest_rates

Usage (from the project root, with the virtual environment activated):
    python src/load_to_duckdb.py
"""

from pathlib import Path

import duckdb

DB_FILE = Path("data/ecb.duckdb")

# One entry per source: CSV file -> table name
SOURCES = {
    Path("data/raw/ecb_exchange_rates.csv"): "raw_exchange_rates",
    Path("data/raw/ecb_interest_rates.csv"): "raw_interest_rates",
}


def main() -> None:
    missing = [str(path) for path in SOURCES if not path.exists()]
    if missing:
        raise SystemExit(f"Missing file(s): {', '.join(missing)}. Run the fetch scripts first.")

    # Opening a connection creates the database file if it does not exist yet.
    con = duckdb.connect(str(DB_FILE))

    for csv_path, table in SOURCES.items():
        # DuckDB reads the CSV directly and guesses the column types.
        # CREATE OR REPLACE makes the script safe to run again: the table is rebuilt each time.
        # The table name cannot be a query parameter, so it comes from our own SOURCES dict.
        con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv(?)", [str(csv_path)])

        # fetchall() returns a list of rows: [(2226,)] -> first row, first column.
        row_count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchall()[0][0]
        print(f"Loaded {row_count} rows into table {table}")
        con.sql(f"DESCRIBE {table}").show()

    con.close()


if __name__ == "__main__":
    main()
