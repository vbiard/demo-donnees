import datetime
from decimal import Decimal

import pandas as pd

from demo_reprise_donnees.load import load, query, target_totals, try_insert_sale
from demo_reprise_donnees.transform import clean

VALID_SALE = {
    "item": "Coffee",
    "quantity": 2,
    "unit_price": Decimal("2.00"),
    "total_amount": Decimal("4.00"),
    "payment_method": "Cash",
    "location": "In-store",
    "transaction_date": datetime.date(2023, 1, 5),
}


def load_rows(make_raw, conninfo, target_dir, *rows):
    result = clean(make_raw(*rows))
    return load(result.clean, result.rejected, conninfo=conninfo, target_dir=target_dir)


def test_load_writes_sales_and_rejects(make_raw, test_conninfo, tmp_path):
    loaded = load_rows(
        make_raw,
        test_conninfo,
        tmp_path,
        ("T1", "Coffee", "2", "2.0", "4.0", "Cash", "", "2023-01-05"),
        ("T2", "Coffee", "1", "2.0", "2.0", "Cash", "In-store", "ERROR"),
    )

    sales = query("SELECT * FROM sales", conninfo=test_conninfo)
    sale = sales.iloc[0]
    assert sales["source_transaction_id"].tolist() == ["T1"]
    assert sale["total_amount"] == Decimal("4.00")
    assert sale["transaction_date"] == datetime.date(2023, 1, 5)
    assert sale["location"] is None

    rejects = query("SELECT * FROM sales_rejects", conninfo=test_conninfo)
    assert rejects["source_transaction_id"].tolist() == ["T2"]
    assert rejects.loc[0, "reject_reason"] == "Missing Transaction Date"
    assert pd.read_csv(loaded.rejects_file)["Transaction ID"].tolist() == ["T2"]


def test_load_is_repeatable(make_raw, test_conninfo, tmp_path):
    row = ("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05")

    load_rows(make_raw, test_conninfo, tmp_path, row)
    load_rows(make_raw, test_conninfo, tmp_path, row)

    assert target_totals(test_conninfo)["rows"] == 1


def test_valid_sale_is_accepted(make_raw, test_conninfo, tmp_path):
    load_rows(make_raw, test_conninfo, tmp_path)

    assert try_insert_sale(VALID_SALE, test_conninfo) == "accepted"


def test_try_insert_never_modifies_the_target(make_raw, test_conninfo, tmp_path):
    load_rows(make_raw, test_conninfo, tmp_path)

    try_insert_sale(VALID_SALE, test_conninfo)

    assert target_totals(test_conninfo)["rows"] == 0


def test_database_refuses_inconsistent_sales(make_raw, test_conninfo, tmp_path):
    load_rows(make_raw, test_conninfo, tmp_path)
    cases = {
        "sales_total_matches": {"total_amount": Decimal("5.00")},
        "sales_price_matches_menu": {"unit_price": Decimal("2.50"), "total_amount": Decimal("5.00")},
        "sales_item_known": {"item": "Pizza"},
        "sales_quantity_positive": {"quantity": 0, "total_amount": Decimal("0.00")},
        "sales_payment_method_known": {"payment_method": "Bitcoin"},
        "sales_location_known": {"location": "Drive"},
    }

    for constraint, change in cases.items():
        outcome = try_insert_sale({**VALID_SALE, **change}, test_conninfo)
        assert outcome == f"refused: {constraint}", change
