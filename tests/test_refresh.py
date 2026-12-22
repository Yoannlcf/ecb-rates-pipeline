"""
Test how the dashboard gets a recent database: the published one, its own one, or a new run of the pipeline.

The download is replaced by a fake one that returns the bytes of a real, small DuckDB file.
"""

import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pytest
import requests

from src import refresh


def create_db(db_file, age: timedelta):
    """A database with only the table that refresh.py reads: the time of the last build."""
    built_at = datetime.now(timezone.utc).replace(tzinfo=None) - age
    con = duckdb.connect(str(db_file))
    con.execute("CREATE TABLE last_build AS SELECT CAST(? AS TIMESTAMP) AS built_at", [built_at])
    con.close()
    return built_at


class FakeDownload:
    """Imitates the answer of GitHub: the content of a file, or an error."""

    def __init__(self, content: bytes, status_code: int = 200):
        self.content = content
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


@pytest.fixture
def local_db(monkeypatch, tmp_path):
    """Where the dashboard keeps its database. The file does not exist yet."""
    db_file = tmp_path / "data" / "ecb.duckdb"
    monkeypatch.setattr(refresh, "DB_FILE", db_file)
    return db_file


@pytest.fixture
def pipeline_runs(monkeypatch):
    """Replace the pipeline. The list receives one item each time it is started."""
    runs = []
    monkeypatch.setattr(refresh, "run_pipeline", lambda: runs.append("run"))
    return runs


@pytest.fixture
def publish(monkeypatch, tmp_path):
    """Publish a database of a given age on the fake GitHub."""

    def install(age: timedelta):
        published_file = tmp_path / "published_on_github.duckdb"
        built_at = create_db(published_file, age)
        content = published_file.read_bytes()
        monkeypatch.setattr("requests.get", lambda url, timeout=None: FakeDownload(content))
        return built_at

    return install


@pytest.fixture
def nothing_published(monkeypatch):
    monkeypatch.setattr("requests.get", lambda url, timeout=None: FakeDownload(b"Not Found", 404))


def test_published_database_is_used_when_there_is_no_local_one(local_db, publish, pipeline_runs):
    built_at = publish(age=timedelta(hours=16))
    refresh.refresh_database()
    assert refresh.last_build(local_db) == built_at
    assert pipeline_runs == []


def test_more_recent_local_database_is_kept(local_db, publish, pipeline_runs):
    # Case of a developer who has just run the pipeline: the download must not erase this work.
    publish(age=timedelta(hours=16))
    local_db.parent.mkdir()
    built_at = create_db(local_db, age=timedelta(minutes=5))
    refresh.refresh_database()
    assert refresh.last_build(local_db) == built_at
    assert pipeline_runs == []


def test_database_of_friday_is_still_valid_on_monday(local_db, publish, pipeline_runs):
    publish(age=timedelta(days=3, hours=2))
    refresh.refresh_database()
    assert pipeline_runs == []


def test_pipeline_runs_here_when_the_published_database_is_too_old(local_db, publish, pipeline_runs):
    publish(age=timedelta(days=5))
    refresh.refresh_database()
    assert pipeline_runs == ["run"]


def test_pipeline_runs_here_when_nothing_is_published(local_db, nothing_published, pipeline_runs):
    refresh.refresh_database()
    assert pipeline_runs == ["run"]


def test_failed_download_keeps_a_recent_local_database(local_db, nothing_published, pipeline_runs):
    local_db.parent.mkdir()
    built_at = create_db(local_db, age=timedelta(hours=20))
    refresh.refresh_database()
    assert refresh.last_build(local_db) == built_at
    assert pipeline_runs == []


def test_file_that_is_not_a_database_is_refused(local_db, monkeypatch, pipeline_runs):
    monkeypatch.setattr("requests.get", lambda url, timeout=None: FakeDownload(b"<html>GitHub is down</html>"))
    refresh.refresh_database()
    assert not local_db.exists()
    assert pipeline_runs == ["run"]


def test_journal_left_by_a_crash_does_not_block_the_new_database(local_db, publish):
    # DuckDB writes in a .wal file before the database itself. This small program stops without
    # closing the database, as in a crash: the .wal file stays there.
    local_db.parent.mkdir()
    crash = (
        "import duckdb, os, sys; con = duckdb.connect(sys.argv[1]); "
        "con.execute('CREATE TABLE unfinished AS SELECT 1 AS a'); os._exit(1)"
    )
    subprocess.run([sys.executable, "-c", crash, str(local_db)])
    assert Path(f"{local_db}.wal").exists()

    built_at = publish(age=timedelta(hours=16))
    refresh.refresh_database()
    assert refresh.last_build(local_db) == built_at


def test_database_built_by_an_older_version_cannot_be_used(local_db):
    # Before the last_build model existed, the marts did not have the three key rates.
    local_db.parent.mkdir()
    con = duckdb.connect(str(local_db))
    con.execute("CREATE TABLE fct_daily_rates AS SELECT 1.10 AS rate")
    con.close()
    assert refresh.last_build(local_db) is None
