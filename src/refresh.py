"""
Give the dashboard a recent database.

    1. Download the database published by the daily run (.github/workflows/daily.yml)
       and keep it if it is more recent than the local one. This takes a few seconds.
    2. If the local database is still missing or too old, run the pipeline here.
       This is the safety net: it takes longer and needs the ECB API.

Usage (from the project root, with the virtual environment activated):
    python -m src.refresh

The dashboard calls refresh_database() at most once per hour.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import requests

from src.pipeline import run_pipeline

PUBLISHED_DB_URL = "https://github.com/Yoannlcf/ecb-rates-pipeline/releases/download/daily-data/ecb.duckdb"
DB_FILE = Path("data/ecb.duckdb")

# The database of Friday evening is only replaced on Monday evening, 3 days later.
# After 4 days, at least one daily run is missing.
MAX_AGE = timedelta(days=4)


def last_build(db_file: Path) -> datetime | None:
    """Time (UTC) of the last successful build, or None if the dashboard cannot use this file:
    it does not exist, it is not a database, or an older version of the project built it."""
    if not db_file.exists():
        return None
    try:
        with duckdb.connect(str(db_file), read_only=True) as con:
            return con.execute("SELECT built_at FROM last_build").fetchone()[0]
    except duckdb.Error:
        return None


def download_published_database() -> None:
    """Replace the local database with the published one, if the published one is more recent."""
    response = requests.get(PUBLISHED_DB_URL, timeout=60)
    response.raise_for_status()

    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    downloaded_file = DB_FILE.with_name("published.duckdb")
    downloaded_file.write_bytes(response.content)

    published, local = last_build(downloaded_file), last_build(DB_FILE)
    if published is not None and (local is None or published > local):
        # A .wal file (DuckDB's journal) left by a crash belongs to the old database: remove it.
        Path(f"{DB_FILE}.wal").unlink(missing_ok=True)
        downloaded_file.replace(DB_FILE)  # in one step: nobody can read a half-written file
    else:
        downloaded_file.unlink()


def refresh_database() -> None:
    try:
        download_published_database()
    except (requests.RequestException, OSError) as error:  # no connection, nothing published yet...
        print(f"Published database not used: {error}")

    built_at = last_build(DB_FILE)
    now = datetime.now(timezone.utc).replace(tzinfo=None)  # UTC, like built_at
    if built_at is None or now - built_at > MAX_AGE:
        run_pipeline()


if __name__ == "__main__":
    refresh_database()
    print(f"Database built on {last_build(DB_FILE):%Y-%m-%d %H:%M} UTC")
