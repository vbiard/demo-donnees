"""Daily import of the cash register exports.

Scenario: every night, the cash register software drops the day's sales into
imports/, as a CSV file in the same format as the migrated source. The import:
1. sets aside the duplicates: rows repeated in the file, or sales already in
   the database;
2. cleans the other rows with the rules of the migration (transform.py):
   values that can be deduced are completed, incomplete rows are rejected;
3. loads the valid rows into sales, in a single transaction, and records the
   file in import_log and the rows set aside in import_rejects;
4. moves the file to imports/traites/, or to imports/erreurs/ if it could not
   be loaded.

As the demonstration data covers 2023, the export of a given day holds the
sales of the same day in 2023. The register is simulated by
generate_export().
"""

import argparse
import random
import shutil
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
import psycopg

from demo_reprise_donnees.config import PROJECT_DIR, database_conninfo
from demo_reprise_donnees.extract import load_raw
from demo_reprise_donnees.load import (
    COLUMN_MAPPING,
    OPERATIONS_FILE,
    TARGET_COLUMNS,
    copy_rows,
    records,
    to_target_model,
)
from demo_reprise_donnees.quality import INVALID_MARKERS, rows_with_invalid
from demo_reprise_donnees.reference import LOCATIONS, MENU_PRICES, PAYMENT_METHODS
from demo_reprise_donnees.transform import clean

IMPORT_DIR = PROJECT_DIR / "imports"
DONE_DIR = "traites"
FAILED_DIR = "erreurs"
SOURCE_COLUMNS = list(COLUMN_MAPPING)
DEMO_YEAR = 2023

DUPLICATE_IN_FILE = "Doublon : ligne répétée dans le fichier"
DUPLICATE_IN_DATABASE = "Doublon : vente déjà présente dans la base"
MISSING_ID = "Non renseigné : identifiant de transaction"


# Simulated cash register -------------------------------------------------------


def demo_date(day: date) -> date:
    """Same day in the year covered by the demonstration data."""
    return date(DEMO_YEAR, day.month, min(day.day, 28) if day.month == 2 else day.day)


# Defects of the export, as found in the source file: each one either leaves a
# value the cleaning rules can deduce, or makes the row incomplete.
DEFECTS = [
    ("Price Per Unit", ""),         # deduced from the item
    ("Total Spent", "ERROR"),       # deduced from quantity x price
    ("Quantity", "UNKNOWN"),        # deduced from total / price
    ("Item", "UNKNOWN"),            # deduced from the price when it is unique
    ("Payment Method", "ERROR"),    # optional: left empty
    ("Location", "UNKNOWN"),        # optional: left empty
    ("Transaction Date", "ERROR"),  # cannot be deduced: row rejected
]


def generate_export(day: date) -> pd.DataFrame:
    """Sales of one day as exported by the cash register, defects included.

    The content only depends on the day, so a file can be generated again.
    """
    rng = random.Random(day.toordinal())
    rows = []
    for number in range(1, rng.randint(25, 35) + 1):
        item = rng.choice(list(MENU_PRICES))
        quantity = rng.randint(1, 5)
        price = MENU_PRICES[item]
        row = {
            "Transaction ID": f"TXN_{day:%y%m%d}{number:03d}",
            "Item": item,
            "Quantity": str(quantity),
            "Price Per Unit": f"{price:.1f}",
            "Total Spent": f"{quantity * price:.1f}",
            "Payment Method": rng.choice(PAYMENT_METHODS),
            "Location": rng.choice(LOCATIONS),
            "Transaction Date": day.isoformat(),
        }
        if rng.random() < 0.2:
            column, value = rng.choice(DEFECTS)
            row[column] = value
        rows.append(row)
    if rng.random() < 0.5:  # a sale sent twice
        rows.append(dict(rng.choice(rows)))
    return pd.DataFrame(rows, columns=SOURCE_COLUMNS)


def export_file_name(day: date) -> str:
    return f"caisse_{day:%Y-%m-%d}.csv"


def write_export(day: date, import_dir: Path = IMPORT_DIR) -> Path:
    """Write the export of the day into the import folder; return its path."""
    import_dir.mkdir(parents=True, exist_ok=True)
    path = import_dir / export_file_name(day)
    generate_export(day).to_csv(path, index=False)
    return path


# Import ------------------------------------------------------------------------


@dataclass
class ImportResult:
    file: Path
    rows_read: int
    rows_loaded: int
    rows_corrected: int
    rows_rejected: int
    rows_duplicate: int
    succeeded: bool
    message: str


def _known_ids(connection: psycopg.Connection, ids: list[str]) -> set[str]:
    """Transaction identifiers already in the database, among the given ones."""
    rows = connection.execute(
        "SELECT source_transaction_id FROM sales WHERE source_transaction_id = ANY(%s) "
        "UNION SELECT source_transaction_id FROM sales_rejects WHERE source_transaction_id = ANY(%s)",
        (ids, ids),
    ).fetchall()
    return {row[0] for row in rows}


def _set_aside(raw: pd.DataFrame, reasons: pd.Series) -> list[tuple]:
    """Rows of the file that are not loaded, as written in the file."""
    rows = raw.loc[reasons.index]
    return [
        (int(line), *[value if value != "" else None for value in row], reason)
        for line, row, reason in zip(rows.index, rows.itertuples(index=False), reasons)
    ]


def _count(value: int, singular: str, plural: str) -> str:
    """Number and words, agreed in French (0 and 1 take the singular)."""
    return f"{value:,}".replace(",", " ") + " " + (singular if value <= 1 else plural)


def _summary(read, loaded, corrected, rejected, duplicate) -> str:
    return (f"{_count(read, 'ligne', 'lignes')} : "
            f"{_count(loaded, 'chargée', 'chargées')} (dont {_count(corrected, 'corrigée', 'corrigées')}), "
            f"{_count(rejected, 'rejetée', 'rejetées')}, "
            f"{_count(duplicate, 'doublon écarté', 'doublons écartés')}.")


def _log(cursor: psycopg.Cursor, path: Path, imported_at: datetime, counts: tuple,
         succeeded: bool, message: str) -> int:
    return cursor.execute(
        "INSERT INTO import_log (imported_at, file_name, rows_read, rows_loaded, rows_corrected, "
        "rows_rejected, rows_duplicate, succeeded, message) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING import_id",
        (imported_at, path.name, *counts, succeeded, message),
    ).fetchone()[0]


def _move(path: Path, folder: str, imported_at: datetime) -> Path:
    """Move an imported file to a subfolder, without replacing an earlier one."""
    target = path.parent / folder / path.name
    if target.exists():
        target = target.with_stem(f"{path.stem}_{imported_at:%Y%m%dT%H%M%S}")
    target.parent.mkdir(exist_ok=True)
    return Path(shutil.move(path, target))


def import_file(path: Path, conninfo: str | None = None) -> ImportResult:
    """Import one export file; see the module description."""
    conninfo = conninfo or database_conninfo()
    imported_at = datetime.now(UTC)
    try:
        raw = load_raw(path)
        missing = [column for column in SOURCE_COLUMNS if column not in raw.columns]
        if missing:
            raise ValueError("colonnes absentes : " + ", ".join(missing))
        raw = raw[SOURCE_COLUMNS]
        raw.index = range(2, len(raw) + 2)  # line numbers, after the header

        with psycopg.connect(conninfo) as connection:
            ids = raw["Transaction ID"]
            known = _known_ids(connection, ids.tolist())
            reasons = pd.Series(None, index=raw.index, dtype=object)
            reasons[ids.isin(INVALID_MARKERS.values())] = MISSING_ID
            reasons[reasons.isna() & ids.duplicated()] = DUPLICATE_IN_FILE
            reasons[reasons.isna() & ids.isin(known)] = DUPLICATE_IN_DATABASE
            duplicate = int(reasons.str.startswith("Doublon", na=False).sum())

            candidates = raw[reasons.isna()]
            result = clean(candidates)
            reasons[result.rejected.index] = result.rejected["Reject Reason"]
            corrected = int(rows_with_invalid(candidates.loc[result.clean.index]).sum())
            counts = (len(raw), len(result.clean), corrected,
                      int(reasons.notna().sum()) - duplicate, duplicate)

            with connection.cursor() as cursor:
                import_id = _log(cursor, path, imported_at, counts, True, _summary(*counts))
                sales = to_target_model(result.clean)
                copy_rows(cursor, "sales", TARGET_COLUMNS, records(sales, TARGET_COLUMNS))
                copy_rows(
                    cursor, "import_rejects",
                    ["import_id", "line_number", *TARGET_COLUMNS, "reject_reason"],
                    [(import_id, *row) for row in _set_aside(raw, reasons.dropna())],
                )
    except Exception as error:
        message = f"Échec de l'import, aucune ligne chargée : {error}"
        with psycopg.connect(conninfo) as connection, connection.cursor() as cursor:
            _log(cursor, path, imported_at, (0, 0, 0, 0, 0), False, message)
        moved = _move(path, FAILED_DIR, imported_at)
        return ImportResult(moved, 0, 0, 0, 0, 0, False, message)

    moved = _move(path, DONE_DIR, imported_at)
    return ImportResult(moved, *counts, True, _summary(*counts))


def import_all(import_dir: Path = IMPORT_DIR, conninfo: str | None = None) -> list[ImportResult]:
    """Import every file waiting in the import folder, oldest name first."""
    conninfo = conninfo or database_conninfo()
    with psycopg.connect(conninfo) as connection:
        connection.execute(OPERATIONS_FILE.read_text())
    return [import_file(path, conninfo) for path in sorted(import_dir.glob("*.csv"))]


# Commands ----------------------------------------------------------------------


def main_export() -> None:
    """Command cash-register-export."""
    parser = argparse.ArgumentParser(description="Write the simulated cash register export of a day.")
    parser.add_argument("--date", type=date.fromisoformat,
                        help=f"day of {DEMO_YEAR} to export (default: today's date in {DEMO_YEAR})")
    args = parser.parse_args()
    day = args.date or demo_date(datetime.now(UTC).date())
    path = write_export(day)
    print(f"Export written: {path.relative_to(PROJECT_DIR)}")


def main_import() -> None:
    """Command data-import."""
    argparse.ArgumentParser(description="Import the files waiting in imports/.").parse_args()
    results = import_all()
    if not results:
        print("No file to import.")
    for result in results:
        status = "OK" if result.succeeded else "FAILED"
        print(f"Import {status}: {result.file.name} {result.message}")
    if not all(result.succeeded for result in results):
        sys.exit(1)
