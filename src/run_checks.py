"""
Run every data quality check in sql/checks/ against the DuckDB database.

Convention: each check is a SELECT that returns the *problematic* rows.
    0 rows returned  -> PASS
    1+ rows returned -> FAIL (the rows are printed to help investigate)

Usage (from the project root, with the virtual environment activated):
    python src/run_checks.py

The script exits with code 1 if at least one check fails. The pipeline calls
stop_if_a_check_fails() before dbt, and the dashboard reuses run_all_checks()
to display the data quality status.
"""

import sys
from pathlib import Path

import duckdb
import pandas as pd

DB_FILE = Path("data/ecb.duckdb")
CHECKS_DIR = Path("sql/checks")


def run_all_checks() -> list[tuple[str, pd.DataFrame]]:
    """Run each check and return a list of (file name, problematic rows)."""
    check_files = sorted(CHECKS_DIR.glob("*.sql"))
    if not check_files:
        raise FileNotFoundError(f"No .sql file found in {CHECKS_DIR}/")

    con = duckdb.connect(str(DB_FILE), read_only=True)
    try:
        return [
            (check_file.name, con.execute(check_file.read_text(encoding="utf-8")).df())
            for check_file in check_files
        ]
    finally:
        con.close()


def stop_if_a_check_fails() -> None:
    """Quality gate: raise an error if the raw data is bad, so that dbt never builds on top of it."""
    results = run_all_checks()
    failed = [name for name, problems in results if not problems.empty]
    print(f"{len(results) - len(failed)}/{len(results)} quality checks passed")
    if failed:
        raise ValueError(f"Data quality checks failed: {', '.join(failed)}")


def main() -> None:
    results = run_all_checks()
    failures = 0

    for name, problems in results:
        if problems.empty:
            print(f"PASS  {name}")
        else:
            failures += 1
            print(f"FAIL  {name}  ({len(problems)} problematic rows)")
            print(problems.head(10).to_string(index=False))
            print()

    print(f"\n{len(results) - failures}/{len(results)} checks passed")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
