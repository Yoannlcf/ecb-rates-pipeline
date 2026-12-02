"""
Run every data quality check in sql/checks/ against the DuckDB database.

Convention: each check is a SELECT that returns the *problematic* rows.
    0 rows returned  -> PASS
    1+ rows returned -> FAIL (the rows are printed to help investigate)

Usage (from the project root, with the virtual environment activated):
    python src/run_checks.py

The script exits with code 1 if at least one check fails, so it can later be
used to stop an automated pipeline (CI, Prefect...) when the data is bad.
"""

import sys
from pathlib import Path

import duckdb

DB_FILE = Path("data/ecb.duckdb")
CHECKS_DIR = Path("sql/checks")


def main() -> None:
    check_files = sorted(CHECKS_DIR.glob("*.sql"))
    if not check_files:
        raise SystemExit(f"No .sql file found in {CHECKS_DIR}/")

    con = duckdb.connect(str(DB_FILE), read_only=True)
    failures = 0

    for check_file in check_files:
        query = check_file.read_text(encoding="utf-8")
        result = con.execute(query).df()  # problematic rows as a pandas DataFrame

        if result.empty:
            print(f"PASS  {check_file.name}")
        else:
            failures += 1
            print(f"FAIL  {check_file.name}  ({len(result)} problematic rows)")
            print(result.head(10).to_string(index=False))
            print()

    con.close()

    print(f"\n{len(check_files) - failures}/{len(check_files)} checks passed")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
