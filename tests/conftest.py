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
