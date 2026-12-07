"""Backups: retention policy, restore check, log and restore."""

import shutil
from datetime import UTC, datetime, timedelta

import pandas as pd
import psycopg
import pytest

from demo_reprise_donnees import backup as backups
from demo_reprise_donnees.load import load, query
from demo_reprise_donnees.transform import clean

needs_client_tools = pytest.mark.skipif(
    shutil.which("pg_dump") is None,
    reason="PostgreSQL client tools not installed: run the tests in the tools image",
)


def test_retention_keeps_last_week_and_one_backup_per_week():
    now = datetime(2026, 12, 7, 3, 30, tzinfo=UTC)  # a Monday
    # One backup per night over 60 days, plus a manual one today.
    stamps = [now - timedelta(days=day) for day in range(60)] + [now + timedelta(hours=7)]
    kept = set(stamps) - backups.to_remove(stamps, now + timedelta(hours=7))

    recent = {stamp for stamp in stamps if stamp > now - timedelta(days=7)}
    assert recent <= kept
    # Sundays are the last backups of the three previous weeks.
    sundays = {now - timedelta(days=days) for days in (1, 8, 15)}
    assert kept == recent | sundays


def test_retention_ignores_gaps():
    now = datetime(2026, 12, 7, tzinfo=UTC)
    stamps = [now - timedelta(days=days) for days in (100, 200, 300, 400, 500)]
    # No recent backup: the last one of each of the four most recent weeks is kept.
    assert backups.to_remove(stamps, now) == {now - timedelta(days=500)}


def test_file_name_gives_the_date():
    file = backups.BACKUP_DIR / "cafe_sales_2026-12-07_033000.dump"
    assert backups.stamp_of(file) == datetime(2026, 12, 7, 3, 30, tzinfo=UTC)
    assert backups.stamp_of(backups.BACKUP_DIR / "notes.dump") is None


@pytest.fixture
def loaded(make_raw, test_conninfo, tmp_path):
    result = clean(
        make_raw(
            ("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05"),
            ("T2", "Tea", "1", "1.5", "1.5", "", "Takeaway", "2023-02-10"),
            ("T3", "Cake", "", "3.0", "", "Cash", "In-store", "2023-03-01"),
        )
    )
    load(result.clean, result.rejected, conninfo=test_conninfo, target_dir=tmp_path)
    with psycopg.connect(test_conninfo) as connection:
        connection.execute("TRUNCATE backup_log")
    return test_conninfo


def log(conninfo):
    return query("SELECT * FROM backup_log ORDER BY backup_id", conninfo=conninfo)


@needs_client_tools
def test_backup_is_checked_and_logged(loaded, tmp_path):
    result = backups.backup(loaded, tmp_path)

    assert result.succeeded, result.message
    assert result.file.exists()
    assert result.figures["sales"] == 2
    assert result.figures["sales_rejects"] == 1
    entry = log(loaded).iloc[-1]
    assert entry["file_name"] == result.file.name
    assert entry["sales_count"] == 2
    assert entry["revenue"] == 5.5
    assert entry["succeeded"]
    assert entry["message"].startswith("Restauration vérifiée")
    # The temporary database used for the check is removed.
    databases = query("SELECT datname FROM pg_database", conninfo=loaded)["datname"]
    assert not databases.str.endswith("_restore_check").any()


@needs_client_tools
def test_failed_check_is_logged_and_deletes_nothing(loaded, tmp_path, monkeypatch):
    old = tmp_path / "cafe_sales_test_2020-01-01_033000.dump"
    old.write_bytes(b"old backup")
    monkeypatch.setattr(backups, "restored_figures", lambda conninfo, path: {"sales": 0})

    result = backups.backup(loaded, tmp_path)

    assert not result.succeeded
    assert result.message.startswith("Échec de la vérification")
    assert old.exists()
    assert not log(loaded).iloc[-1]["succeeded"]


@needs_client_tools
def test_retention_marks_removed_files_in_the_log(loaded, tmp_path):
    first = backups.backup(loaded, tmp_path)
    # Backdate the file and its log entry by two months.
    old_name = "cafe_sales_test_2020-01-01_033000.dump"
    first.file.rename(tmp_path / old_name)
    with psycopg.connect(loaded) as connection:
        connection.execute("UPDATE backup_log SET file_name = %s", (old_name,))
    for weeks in (2, 3, 4):  # one backup in each of three more recent weeks
        stamp = datetime.now(UTC) - timedelta(weeks=weeks)
        (tmp_path / f"cafe_sales_test_{stamp:%Y-%m-%d_%H%M%S}.dump").write_bytes(b"")

    second = backups.backup(loaded, tmp_path)

    assert second.removed == [old_name]
    assert not (tmp_path / old_name).exists()
    entries = log(loaded).set_index("file_name")
    assert pd.notna(entries.loc[old_name, "removed_at"])
    assert entries["removed_at"].isna().sum() == 1


@needs_client_tools
def test_restore_brings_back_the_backed_up_data(loaded, tmp_path):
    saved = backups.backup(loaded, tmp_path)
    with psycopg.connect(loaded) as connection:
        connection.execute("DELETE FROM sales WHERE source_transaction_id = 'T1'")
        # As on a new server, where the data was never loaded.
        connection.execute("REVOKE SELECT ON backup_log FROM cafe_app")

    restored = backups.restore(saved.file, loaded, tmp_path)

    assert restored == saved.figures
    # The current state was backed up first, and the log was kept.
    entries = log(loaded)
    assert len(entries) == 2
    assert entries.iloc[-1]["sales_count"] == 1
    assert saved.file.exists()
    # The application role still reads the restored data.
    with psycopg.connect(loaded) as connection:
        connection.execute("SET ROLE cafe_app")
        assert connection.execute("SELECT sales_count FROM sales_kpis").fetchone() == (2,)
        assert connection.execute("SELECT count(*) FROM backup_log").fetchone() == (2,)
