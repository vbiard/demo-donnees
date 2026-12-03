import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

TARGET_DIR = Path(__file__).resolve().parents[2] / "data" / "target"
DATABASE_FILE = "cafe_sales.db"
REJECTS_FILE = "rejects.csv"

# Mapping from source columns to the target data model.
COLUMN_MAPPING = {
    "Transaction ID": "transaction_id",
    "Item": "item",
    "Quantity": "quantity",
    "Price Per Unit": "unit_price",
    "Total Spent": "total_amount",
    "Payment Method": "payment_method",
    "Location": "location",
    "Transaction Date": "transaction_date",
}

SALES_SCHEMA = """
CREATE TABLE sales (
    transaction_id   TEXT PRIMARY KEY,
    item             TEXT NOT NULL,
    quantity         INTEGER NOT NULL CHECK (quantity > 0),
    unit_price       REAL NOT NULL CHECK (unit_price > 0),
    total_amount     REAL NOT NULL,
    payment_method   TEXT NOT NULL,
    location         TEXT NOT NULL,
    transaction_date TEXT NOT NULL,
    CHECK (total_amount = quantity * unit_price)
)
"""


@dataclass
class LoadResult:
    database: Path
    rejects: Path
    rows_loaded: int
    rows_rejected: int


def to_target_model(clean: pd.DataFrame) -> pd.DataFrame:
    """Rename columns to the target model and format dates as ISO text."""
    target = clean.rename(columns=COLUMN_MAPPING)[list(COLUMN_MAPPING.values())]
    target["transaction_date"] = target["transaction_date"].dt.strftime("%Y-%m-%d")
    return target


def load(
    clean: pd.DataFrame,
    rejected: pd.DataFrame,
    target_dir: Path = TARGET_DIR,
) -> LoadResult:
    """Load clean rows into a fresh SQLite database and export rejects to CSV.

    The database is recreated on each run so the load is repeatable. The
    schema enforces the business constraints, so any invalid row makes the
    whole load fail instead of being silently stored.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    database = target_dir / DATABASE_FILE
    rejects = target_dir / REJECTS_FILE

    database.unlink(missing_ok=True)
    with sqlite3.connect(database) as connection:
        connection.execute(SALES_SCHEMA)
        to_target_model(clean).to_sql(
            "sales", connection, if_exists="append", index=False
        )
    connection.close()

    rejected.to_csv(rejects, index=False)
    return LoadResult(
        database=database,
        rejects=rejects,
        rows_loaded=len(clean),
        rows_rejected=len(rejected),
    )


def read_sales(database: Path = TARGET_DIR / DATABASE_FILE) -> pd.DataFrame:
    """Read back the loaded sales table from the target database."""
    with sqlite3.connect(database) as connection:
        sales = pd.read_sql("SELECT * FROM sales", connection)
    connection.close()
    return sales
