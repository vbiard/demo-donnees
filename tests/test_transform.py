import pandas as pd

from demo_reprise_donnees.transform import NOT_SPECIFIED, clean


def only_row(df: pd.DataFrame) -> pd.Series:
    assert len(df) == 1
    return df.iloc[0]


def test_valid_row_is_kept_unchanged(make_raw):
    raw = make_raw(("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05"))

    result = clean(raw)

    row = only_row(result.clean)
    assert row["Item"] == "Coffee"
    assert row["Quantity"] == 2
    assert row["Total Spent"] == 4.0
    assert result.rejected.empty


def test_price_is_deduced_from_item(make_raw):
    raw = make_raw(("T1", "Salad", "2", "ERROR", "", "Cash", "In-store", "2023-01-05"))

    row = only_row(clean(raw).clean)

    assert row["Price Per Unit"] == 5.0
    assert row["Total Spent"] == 10.0


def test_item_is_deduced_from_unique_price(make_raw):
    raw = make_raw(("T1", "UNKNOWN", "3", "1.5", "4.5", "Cash", "In-store", "2023-01-05"))

    row = only_row(clean(raw).clean)

    assert row["Item"] == "Tea"


def test_item_is_not_guessed_from_shared_price(make_raw):
    # 3.0 is the price of both Cake and Juice.
    raw = make_raw(("T1", "", "3", "3.0", "9.0", "Cash", "In-store", "2023-01-05"))

    result = clean(raw)

    assert result.clean.empty
    assert only_row(result.rejected)["Reject Reason"] == "Missing Item"


def test_quantity_is_deduced_from_total_and_price(make_raw):
    raw = make_raw(("T1", "Cake", "ERROR", "3.0", "12.0", "Cash", "In-store", "2023-01-05"))

    row = only_row(clean(raw).clean)

    assert row["Quantity"] == 4


def test_non_whole_quantity_is_not_accepted(make_raw):
    raw = make_raw(("T1", "Cake", "", "3.0", "10.0", "Cash", "In-store", "2023-01-05"))

    result = clean(raw)

    assert result.clean.empty
    assert only_row(result.rejected)["Reject Reason"] == "Missing Quantity"


def test_rules_feed_each_other(make_raw):
    # Price comes from total / quantity, then the unique price gives the item.
    raw = make_raw(("T1", "ERROR", "2", "UNKNOWN", "10.0", "Cash", "In-store", "2023-01-05"))

    row = only_row(clean(raw).clean)

    assert row["Price Per Unit"] == 5.0
    assert row["Item"] == "Salad"


def test_optional_columns_are_labelled_not_rejected(make_raw):
    raw = make_raw(("T1", "Coffee", "1", "2.0", "2.0", "ERROR", "", "2023-01-05"))

    row = only_row(clean(raw).clean)

    assert row["Payment Method"] == NOT_SPECIFIED
    assert row["Location"] == NOT_SPECIFIED


def test_missing_date_is_rejected_with_reason(make_raw):
    raw = make_raw(("T1", "Coffee", "1", "2.0", "2.0", "Cash", "In-store", "UNKNOWN"))

    result = clean(raw)

    assert result.clean.empty
    assert only_row(result.rejected)["Reject Reason"] == "Missing Transaction Date"


def test_report_counts_each_rule(make_raw):
    raw = make_raw(
        ("T1", "Salad", "2", "ERROR", "10.0", "Cash", "In-store", "2023-01-05"),
        ("T2", "Coffee", "1", "2.0", "2.0", "", "In-store", "2023-01-05"),
    )

    report = clean(raw).report.set_index("rule")["cells_fixed"]

    assert report["price_from_item"] == 1
    assert report["fill_payment_method"] == 1
    assert report["fill_location"] == 0
