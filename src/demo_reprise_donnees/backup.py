"""Back up the database, check each backup by restoring it, keep a history.

A backup run:
1. dumps the database with pg_dump into backups/, in a file named after the
   date and time (UTC);
2. restores the file into a temporary database and checks that it holds the
   same rows, revenue and quantities as the database at the time of the dump;
3. after a successful check, deletes the files that fall outside the
   retention policy;
4. records the result in the backup_log table, shown in the application.

The log tables are left out of the backups, so that restoring a backup does
not rewrite the history of the backups.
"""

import argparse
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from demo_reprise_donnees.config import PROJECT_DIR, database_conninfo
from demo_reprise_donnees.load import OPERATIONS_FILE, ensure_app_role

BACKUP_DIR = PROJECT_DIR / "backups"
LOG_TABLES = ["backup_log", "import_log", "import_rejects"]

# Retention: every backup of the last 7 days, and the last backup of each of
# the 4 most recent weeks.
KEEP_DAYS = 7
KEEP_WEEKS = 4

STAMP_FORMAT = "%Y-%m-%d_%H%M%S"
FILE_PATTERN = re.compile(r"_(\d{4}-\d{2}-\d{2}_\d{6})\.dump$")


@dataclass
class BackupResult:
    started_at: datetime
    duration_seconds: float
    file: Path | None
    figures: dict
    succeeded: bool
    message: str
    removed: list[str] = field(default_factory=list)


# Comparison between the database and a restored copy ---------------------------


def figures(connection: psycopg.Connection) -> dict:
    """Row count of every table, plus the revenue and quantities of the sales.

    The log tables are left out, as they are not part of the backups.
    """
    tables = connection.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
        "AND tablename <> ALL(%s) ORDER BY tablename",
        (LOG_TABLES,),
    ).fetchall()
    result = {}
    for (table,) in tables:
        count = sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
        result[table] = connection.execute(count).fetchone()[0]
    if "sales" in result:
        revenue, quantity = connection.execute(
            "SELECT coalesce(sum(total_amount), 0), coalesce(sum(quantity), 0) FROM sales"
        ).fetchone()
        result["sales revenue"] = revenue
        result["sales quantity"] = quantity
    return result


def differences(expected: dict, actual: dict) -> list[str]:
    """Figures that differ between the database and its restored copy."""
    return [
        f"{name}: {expected.get(name)} -> {actual.get(name)}"
        for name in sorted(expected.keys() | actual.keys())
        if expected.get(name) != actual.get(name)
    ]


# PostgreSQL client tools -------------------------------------------------------


def _client_env(conninfo: str) -> dict:
    """Environment variables giving the connection to pg_dump and pg_restore.

    Passing the password this way keeps it out of the command line.
    """
    params = conninfo_to_dict(conninfo)
    names = {"host": "PGHOST", "port": "PGPORT", "user": "PGUSER",
             "password": "PGPASSWORD", "dbname": "PGDATABASE"}
    return os.environ | {env: str(params[key]) for key, env in names.items() if key in params}


def _run(command: list[str], conninfo: str) -> None:
    """Run a client tool; on failure, raise an error carrying its message."""
    completed = subprocess.run(command, env=_client_env(conninfo), capture_output=True, text=True)
    if completed.returncode != 0:
        lines = completed.stderr.strip().splitlines() or [f"{command[0]}: exit code {completed.returncode}"]
        raise RuntimeError(lines[-1])


def dump(conninfo: str, path: Path) -> dict:
    """Dump the database into path; return its figures at the time of the dump.

    pg_dump reads the database through a snapshot exported by this
    connection, so the figures and the file describe exactly the same state,
    even if the application writes during the dump.
    """
    with psycopg.connect(conninfo) as connection:
        connection.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        snapshot = connection.execute("SELECT pg_export_snapshot()").fetchone()[0]
        expected = figures(connection)
        _run(
            ["pg_dump", "--format=custom", "--no-password", f"--snapshot={snapshot}",
             *[f"--exclude-table=public.{table}" for table in LOG_TABLES],
             f"--file={path}"],
            conninfo,
        )
    return expected


def restored_figures(conninfo: str, path: Path) -> dict:
    """Restore path into a temporary database and return its figures."""
    check_database = conninfo_to_dict(conninfo)["dbname"] + "_restore_check"
    check_conninfo = make_conninfo(conninfo, dbname=check_database)

    def drop(admin: psycopg.Connection) -> None:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
            sql.Identifier(check_database)))

    with psycopg.connect(conninfo, autocommit=True) as admin:
        drop(admin)
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
            sql.Identifier(check_database)))
        try:
            _run(["pg_restore", "--exit-on-error", "--no-password",
                  f"--dbname={check_database}", str(path)], check_conninfo)
            with psycopg.connect(check_conninfo) as connection:
                return figures(connection)
        finally:
            drop(admin)


# Retention ---------------------------------------------------------------------


def stamp_of(file: Path) -> datetime | None:
    """Date and time of a backup, read from its file name."""
    match = FILE_PATTERN.search(file.name)
    return datetime.strptime(match.group(1), STAMP_FORMAT).replace(tzinfo=UTC) if match else None


def to_remove(stamps: list[datetime], now: datetime,
              days: int = KEEP_DAYS, weeks: int = KEEP_WEEKS) -> set[datetime]:
    """Backups outside the retention policy, among the given dates."""
    recent = {stamp for stamp in stamps if now - stamp < timedelta(days=days)}
    last_of_week = {}
    for stamp in sorted(stamps, reverse=True):
        last_of_week.setdefault(stamp.isocalendar()[:2], stamp)
    return set(stamps) - recent - set(list(last_of_week.values())[:weeks])


def apply_retention(backup_dir: Path, now: datetime, protected: Path | None = None) -> list[str]:
    """Delete the backup files outside the retention policy; return their names.

    The protected file, for example the one being restored, is never deleted.
    """
    files = {stamp_of(file): file for file in backup_dir.glob("*.dump") if stamp_of(file)}
    removed = sorted(
        files[stamp].name for stamp in to_remove(list(files), now)
        if protected is None or files[stamp].resolve() != protected.resolve()
    )
    for name in removed:
        (backup_dir / name).unlink()
    return removed


# Backup and restore ------------------------------------------------------------


def _format_number(value) -> str:
    return f"{value:,}".replace(",", " ")


def _format_amount(value: Decimal) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def _check_message(expected: dict) -> str:
    tables = len([name for name in expected if " " not in name])
    if "sales" not in expected:
        return f"Restauration vérifiée : {tables} tables identiques."
    return (f"Restauration vérifiée : {tables} tables identiques, "
            f"dont {_format_number(expected['sales'])} ventes.")


def _log(conninfo: str, result: BackupResult) -> None:
    with psycopg.connect(conninfo) as connection:
        connection.execute(
            "INSERT INTO backup_log (started_at, duration_seconds, file_name, size_bytes, "
            "sales_count, revenue, succeeded, message) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (
                result.started_at,
                round(result.duration_seconds, 1),
                result.file.name if result.file else None,
                result.file.stat().st_size if result.file and result.file.exists() else None,
                result.figures.get("sales"),
                result.figures.get("sales revenue"),
                result.succeeded,
                result.message,
            ),
        )
        if result.removed:
            connection.execute(
                "UPDATE backup_log SET removed_at = now() "
                "WHERE file_name = ANY(%s) AND removed_at IS NULL",
                (result.removed,),
            )


def backup(conninfo: str | None = None, backup_dir: Path = BACKUP_DIR,
           protected: Path | None = None) -> BackupResult:
    """Back up the database, check the backup by restoring it, log the result.

    The protected file is kept whatever the retention policy.
    """
    conninfo = conninfo or database_conninfo()
    with psycopg.connect(conninfo) as connection:
        connection.execute(OPERATIONS_FILE.read_text())

    database = conninfo_to_dict(conninfo)["dbname"]
    started_at = datetime.now(UTC)
    file = backup_dir / f"{database}_{started_at.strftime(STAMP_FORMAT)}.dump"
    while file.exists():  # another backup in the same second
        time.sleep(1)
        started_at = datetime.now(UTC)
        file = backup_dir / f"{database}_{started_at.strftime(STAMP_FORMAT)}.dump"
    start = time.monotonic()
    expected, removed = {}, []
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
        expected = dump(conninfo, file)
    except Exception as error:
        file.unlink(missing_ok=True)
        file, succeeded, message = None, False, f"Échec de la sauvegarde : {error}"
    else:
        try:
            found = differences(expected, restored_figures(conninfo, file))
        except Exception as error:
            found = [str(error)]
        succeeded = not found
        if succeeded:
            message = _check_message(expected)
            removed = apply_retention(backup_dir, started_at, protected)
        else:
            message = "Échec de la vérification par restauration : " + "; ".join(found)

    result = BackupResult(started_at, time.monotonic() - start, file, expected,
                          succeeded, message, removed)
    _log(conninfo, result)
    return result


def restore(file: Path, conninfo: str | None = None, backup_dir: Path = BACKUP_DIR,
            backup_first: bool = True) -> dict:
    """Restore a backup file into the database; return the restored figures.

    The current state of the database is backed up first, so that the restore
    can be undone. The objects in the file replace those of the database; the
    log tables are kept.
    """
    conninfo = conninfo or database_conninfo()
    if not file.exists():
        raise FileNotFoundError(file)
    if backup_first:
        safety = backup(conninfo, backup_dir, protected=file)
        if not safety.succeeded:
            raise RuntimeError(f"backup of the current state failed: {safety.message}")

    with psycopg.connect(conninfo) as connection:
        # Needed by the privileges stored in the backup, on a new server.
        ensure_app_role(connection.cursor())
        connection.execute(OPERATIONS_FILE.read_text())
    _run(["pg_restore", "--clean", "--if-exists", "--single-transaction", "--exit-on-error",
          "--no-password", f"--dbname={conninfo_to_dict(conninfo)['dbname']}", str(file)],
         conninfo)
    with psycopg.connect(conninfo) as connection:
        return figures(connection)


def logged_figures(file_name: str, conninfo: str | None = None) -> tuple | None:
    """Sales count and revenue recorded when the backup file was made."""
    with psycopg.connect(conninfo or database_conninfo()) as connection:
        return connection.execute(
            "SELECT sales_count, revenue FROM backup_log WHERE file_name = %s AND succeeded",
            (file_name,),
        ).fetchone()


# Commands ----------------------------------------------------------------------


def main_backup() -> None:
    """Command db-backup."""
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    result = backup()
    status = "OK" if result.succeeded else "FAILED"
    print(f"Backup {status}: {result.file.name if result.file else '-'} "
          f"({result.duration_seconds:.1f} s) {result.message}")
    for name in result.removed:
        print(f"Removed by the retention policy: {name}")
    if not result.succeeded:
        sys.exit(1)


def main_restore() -> None:
    """Command db-restore."""
    parser = argparse.ArgumentParser(description="Restore a backup file into the database.")
    parser.add_argument("file", type=Path, help="backup file, for example backups/cafe_sales_2026-12-07_033000.dump")
    parser.add_argument("--no-backup-first", action="store_true",
                        help="do not back up the current state first (database unreadable)")
    args = parser.parse_args()
    file = args.file if args.file.is_absolute() else Path.cwd() / args.file
    if not file.exists():
        file = BACKUP_DIR / args.file.name
    restored = restore(file, backup_first=not args.no_backup_first)
    print(f"Restored {file.name}: {_format_number(restored.get('sales', 0))} sales, "
          f"revenue {_format_amount(restored.get('sales revenue', Decimal(0)))}")
    recorded = logged_figures(file.name)
    if recorded:
        same = recorded == (restored.get("sales"), restored.get("sales revenue"))
        print("Same figures as when the backup was made." if same
              else f"Different from the backup log: {recorded[0]} sales, revenue {recorded[1]}")
