import pandas as pd
import pytest

COLUMNS = [
    "Transaction ID",
    "Item",
    "Quantity",
    "Price Per Unit",
    "Total Spent",
    "Payment Method",
    "Location",
    "Transaction Date",
]


@pytest.fixture
def make_raw():
    """Build a raw, all-text DataFrame like the one read from the source CSV."""

    def _make_raw(*rows: tuple[str, ...]) -> pd.DataFrame:
        return pd.DataFrame(rows, columns=COLUMNS, dtype=str)

    return _make_raw


TEST_DATABASE = "cafe_sales_test"


@pytest.fixture(scope="session")
def test_conninfo():
    """Connection to a dedicated test database, created if needed.

    Tests using it are skipped when PostgreSQL is not running
    (start it with `docker compose up -d`).
    """
    psycopg = pytest.importorskip("psycopg")
    from demo_reprise_donnees.config import database_conninfo

    try:
        admin = psycopg.connect(database_conninfo(), autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running: start it with `docker compose up -d`")
    with admin:
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DATABASE,)
        ).fetchone()
        if not exists:
            admin.execute(f"CREATE DATABASE {TEST_DATABASE}")
    return database_conninfo(TEST_DATABASE)
