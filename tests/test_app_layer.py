"""Application layer: dashboard views, rule messages and the cafe_app role."""

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from demo_reprise_donnees.config import APP_ROLE, app_role_password
from demo_reprise_donnees.load import load, query
from demo_reprise_donnees.transform import clean

SALE_COLUMNS = "item, quantity, unit_price, total_amount, payment_method, location, transaction_date"
VALID_SALE = ("Coffee", 2, 2, 4, "Cash", "In-store", "2023-01-05")


@pytest.fixture
def loaded(make_raw, test_conninfo, tmp_path):
    result = clean(
        make_raw(
            ("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05"),
            ("T2", "Tea", "1", "1.5", "1.5", "", "Takeaway", "2023-02-10"),
        )
    )
    load(result.clean, result.rejected, conninfo=test_conninfo, target_dir=tmp_path)
    return test_conninfo


@pytest.fixture
def app_connection(loaded):
    params = conninfo_to_dict(loaded) | {"user": APP_ROLE, "password": app_role_password()}
    with psycopg.connect(make_conninfo(**params)) as connection:
        yield connection
        connection.rollback()


def test_views_aggregate_sales(loaded):
    kpis = query("SELECT * FROM sales_kpis", conninfo=loaded).iloc[0]
    assert kpis["sales_count"] == 2
    assert kpis["revenue"] == 5.5

    by_month = query("SELECT * FROM sales_by_month ORDER BY month", conninfo=loaded)
    assert by_month["revenue"].tolist() == [4, 1.5]

    by_payment = query("SELECT * FROM sales_by_payment_method", conninfo=loaded)
    assert set(by_payment["payment_method"]) == {"Cash", "Non renseigné"}


def test_every_sales_rule_has_a_message(loaded):
    missing = query(
        "SELECT conname FROM pg_constraint "
        "WHERE conrelid = 'sales'::regclass AND contype IN ('c', 'f', 'u') "
        "AND conname NOT IN (SELECT constraint_name FROM constraint_messages)",
        conninfo=loaded,
    )
    assert missing.empty, missing["conname"].tolist()


def test_app_role_can_read_add_and_modify_sales(app_connection):
    app_connection.execute("SELECT * FROM sales_kpis").fetchone()
    sale_id = app_connection.execute(
        f"INSERT INTO sales ({SALE_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "RETURNING sale_id",
        VALID_SALE,
    ).fetchone()[0]
    app_connection.execute(
        "UPDATE sales SET quantity = 3, total_amount = 6 WHERE sale_id = %s", (sale_id,)
    )


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM sales",
        "UPDATE sales SET source_transaction_id = 'X'",
        "SELECT * FROM sales_rejects",
        "UPDATE menu_items SET unit_price = 10",
        "DROP TABLE sales",
    ],
)
def test_app_role_cannot_delete_or_change_structure(app_connection, statement):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app_connection.execute(statement)


def test_app_role_inserts_are_limited(loaded, app_connection):
    with psycopg.connect(loaded, autocommit=True) as owner:
        owner.execute("SELECT setval('app_insert_counter', 500)")
    with pytest.raises(psycopg.errors.CheckViolation, match='constraint "sales_insert_limit"'):
        app_connection.execute(
            f"INSERT INTO sales ({SALE_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s)", VALID_SALE
        )
    message = query(
        "SELECT message FROM constraint_messages WHERE constraint_name = 'sales_insert_limit'",
        conninfo=loaded,
    )
    assert not message.empty


def test_sales_stay_in_the_demo_period(app_connection):
    sale = VALID_SALE[:-1] + ("2026-06-15",)
    with pytest.raises(psycopg.errors.CheckViolation, match="sales_date_in_demo_period"):
        app_connection.execute(
            f"INSERT INTO sales ({SALE_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s)", sale
        )
