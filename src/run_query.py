"""
Run a SQL file against the DuckDB database and print the result.

Usage (from the project root, with the virtual environment activated):
    python src/run_query.py sql/01_overview.sql
"""

import sys
from pathlib import Path

import duckdb

DB_FILE = Path("data/ecb.duckdb")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python src/run_query.py <path/to/query.sql>")

    sql_file = Path(sys.argv[1])
    query = sql_file.read_text(encoding="utf-8")

    # read_only=True: this script can only read, never modify the database.
    con = duckdb.connect(str(DB_FILE), read_only=True)
    print(f"-- {sql_file}")
    con.sql(query).show(max_rows=50)
    con.close()


if __name__ == "__main__":
    main()
