from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pandas as pd
import psycopg
from psycopg import sql

from demo_reprise_donnees.config import (
    APP_ROLE,
    PROJECT_DIR,
    app_role_password,
    database_conninfo,
)
from demo_reprise_donnees.reference import LOCATIONS, MENU_PRICES, PAYMENT_METHODS

SCHEMA_FILE = PROJECT_DIR / "db" / "schema.sql"
OPERATIONS_FILE = PROJECT_DIR / "db" / "operations.sql"
APP_FILE = PROJECT_DIR / "db" / "app.sql"
TARGET_DIR = PROJECT_DIR / "data" / "target"
REJECTS_FILE = "rejects.csv"

# Mapping from source columns to the target data model.
COLUMN_MAPPING = {
    "Transaction ID": "source_transaction_id",
    "Item": "item",
    "Quantity": "quantity",
    "Price Per Unit": "unit_price",
    "Total Spent": "total_amount",
    "Payment Method": "payment_method",
    "Location": "location",
    "Transaction Date": "transaction_date",
}
TARGET_COLUMNS = list(COLUMN_MAPPING.values())


@dataclass
class LoadResult:
    rows_loaded: int
    rows_rejected: int
    rejects_file: Path


def _to_db_value(value):
    """Convert a pandas value to what PostgreSQL expects (NULL, Decimal, date)."""
    if pd.isna(value):
        return None
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, pd.Timestamp):
        return value.date()
    return value


def records(df: pd.DataFrame, columns: list[str]) -> list[tuple]:
    return [tuple(_to_db_value(v) for v in row) for row in df[columns].itertuples(index=False)]


def to_target_model(df: pd.DataFrame) -> pd.DataFrame:
    """Rename source columns to the target data model."""
    return df.rename(columns=COLUMN_MAPPING)


def ensure_app_role(cursor: psycopg.Cursor) -> None:
    """Create the application role if needed and set its password from .env."""
    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,))
    if cursor.fetchone() is None:
        cursor.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(APP_ROLE)))
    cursor.execute(
        sql.SQL("ALTER ROLE {} PASSWORD {}").format(
            sql.Identifier(APP_ROLE), sql.Literal(app_role_password())
        )
    )


def copy_rows(cursor: psycopg.Cursor, table: str, columns: list[str], rows: list[tuple]) -> None:
    with cursor.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def load(
    clean: pd.DataFrame,
    rejected: pd.DataFrame,
    conninfo: str | None = None,
    target_dir: Path = TARGET_DIR,
) -> LoadResult:
    """Recreate the target schema and load reference data, sales and rejects.

    The application layer (views, messages, privileges of the application
    role) is recreated at the same time. The operations log (db/operations.sql)
    is created if needed and kept.

    Everything runs in a single transaction: if any row breaks a database
    constraint, nothing is loaded. Rejects are also exported to CSV, as a
    deliverable for the business.
    """
    sales = to_target_model(clean)
    rejects = to_target_model(rejected).rename(columns={"Reject Reason": "reject_reason"})

    with psycopg.connect(conninfo or database_conninfo()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(SCHEMA_FILE.read_text())
            ensure_app_role(cursor)
            cursor.execute(OPERATIONS_FILE.read_text())
            cursor.execute(APP_FILE.read_text())
            copy_rows(
                cursor,
                "menu_items",
                ["item", "unit_price"],
                [(item, Decimal(str(price))) for item, price in MENU_PRICES.items()],
            )
            copy_rows(cursor, "payment_methods", ["payment_method"], [(p,) for p in PAYMENT_METHODS])
            copy_rows(cursor, "locations", ["location"], [(loc,) for loc in LOCATIONS])
            copy_rows(cursor, "sales", TARGET_COLUMNS, records(sales, TARGET_COLUMNS))
            reject_columns = TARGET_COLUMNS + ["reject_reason"]
            copy_rows(cursor, "sales_rejects", reject_columns, records(rejects, reject_columns))

    target_dir.mkdir(parents=True, exist_ok=True)
    rejects_file = target_dir / REJECTS_FILE
    rejected.to_csv(rejects_file, index=False)
    return LoadResult(
        rows_loaded=len(clean),
        rows_rejected=len(rejected),
        rejects_file=rejects_file,
    )


def query(sql: str, params: tuple = (), conninfo: str | None = None) -> pd.DataFrame:
    """Run a read query on the target database and return the result."""
    with psycopg.connect(conninfo or database_conninfo()) as connection:
        cursor = connection.execute(sql, params)
        columns = [column.name for column in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=columns)


def target_totals(conninfo: str | None = None) -> dict:
    """Row count, revenue and quantities in the target, computed by PostgreSQL."""
    totals = query(
        "SELECT count(*) AS rows, sum(total_amount) AS revenue, sum(quantity) AS quantity "
        "FROM sales",
        conninfo=conninfo,
    )
    return totals.iloc[0].to_dict()


def try_insert_sale(sale: dict, conninfo: str | None = None) -> str:
    """Try to insert a sale and report how the database reacts.

    The transaction is always rolled back, so the target is never modified.
    Returns "accepted" or the name of the constraint that refused the row.
    """
    columns = list(sale)
    sql = (
        f"INSERT INTO sales ({', '.join(columns)}) "
        f"VALUES ({', '.join(['%s'] * len(columns))})"
    )
    with psycopg.connect(conninfo or database_conninfo()) as connection:
        try:
            connection.execute(sql, tuple(sale.values()))
            outcome = "accepted"
        except psycopg.errors.IntegrityError as error:
            outcome = f"refused: {error.diag.constraint_name}"
        connection.rollback()
    return outcome
