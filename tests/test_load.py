import sqlite3

import pandas as pd
import pytest

from demo_reprise_donnees.load import load, read_sales
from demo_reprise_donnees.transform import clean


def test_load_writes_sales_and_rejects(tmp_path, make_raw):
    raw = make_raw(
        ("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05"),
        ("T2", "Coffee", "1", "2.0", "2.0", "Cash", "In-store", "ERROR"),
    )
    result = clean(raw)

    loaded = load(result.clean, result.rejected, target_dir=tmp_path)

    sales = read_sales(loaded.database)
    assert sales["transaction_id"].tolist() == ["T1"]
    assert sales.loc[0, "transaction_date"] == "2023-01-05"
    rejects = pd.read_csv(loaded.rejects)
    assert rejects["Transaction ID"].tolist() == ["T2"]


def test_load_is_repeatable(tmp_path, make_raw):
    raw = make_raw(("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05"))
    result = clean(raw)

    load(result.clean, result.rejected, target_dir=tmp_path)
    loaded = load(result.clean, result.rejected, target_dir=tmp_path)

    assert len(read_sales(loaded.database)) == 1


def test_schema_refuses_inconsistent_total(tmp_path, make_raw):
    raw = make_raw(("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05"))
    result = clean(raw)
    result.clean["Total Spent"] = 999.0

    with pytest.raises(pd.errors.DatabaseError) as error:
        load(result.clean, result.rejected, target_dir=tmp_path)

    assert isinstance(error.value.__cause__, sqlite3.IntegrityError)
    assert "CHECK constraint failed" in str(error.value.__cause__)
