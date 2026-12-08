"""
Build the dbt models and run the dbt tests (dbt build), from Python.

    raw tables -> staging views (stg_*) -> mart tables (fct_daily_rates, agg_yearly_volatility)

Usage (from the project root, with the virtual environment activated):
    python -m src.run_dbt

The pipeline calls main() after loading the raw data, so the dashboard always
reads up-to-date mart tables.
"""

import os
import subprocess
import sys
from pathlib import Path

DBT_DIR = Path("ecb_dbt")
DB_FILE = Path("data/ecb.duckdb")


def main() -> None:
    # profiles.yml reads the database path from this environment variable.
    # An absolute path works wherever dbt is launched from.
    env = {**os.environ, "DUCKDB_PATH": str(DB_FILE.resolve())}

    # Same as typing "dbt build ..." in the terminal. dbt runs in a separate process
    # (sys.executable = the Python of the current virtual environment): when it ends,
    # its connection to DuckDB is closed, so the dashboard can open the file right after.
    command = [
        sys.executable, "-c", "from dbt.cli.main import cli; cli()",
        "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR),
    ]
    result = subprocess.run(command, env=env)
    if result.returncode != 0:
        raise RuntimeError("dbt build failed: a model or a data test did not pass (see the log above).")


if __name__ == "__main__":
    main()
