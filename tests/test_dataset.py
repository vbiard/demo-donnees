"""Checks on the real dataset, guarding the figures quoted in the README and docs."""

import pandas as pd
import pytest

from demo_reprise_donnees.extract import RAW_DIR, RAW_FILE, load_raw
from demo_reprise_donnees.quality import rows_with_invalid
from demo_reprise_donnees.reference import MENU_PRICES
from demo_reprise_donnees.transform import REQUIRED_COLUMNS, clean

pytestmark = pytest.mark.skipif(
    not (RAW_DIR / RAW_FILE).exists(),
    reason="dataset not downloaded: run `uv run demo-reprise-donnees` first",
)


@pytest.fixture(scope="module")
def raw():
    return load_raw()


@pytest.fixture(scope="module")
def result(raw):
    return clean(raw)


def test_readme_figures(raw, result):
    assert len(raw) == 10_000
    assert (~rows_with_invalid(raw)).sum() == 3_089
    assert len(result.clean) == 9_064
    assert len(result.rejected) == 936
    assert len(result.clean) - 3_089 == 5_975


def test_example_report_figures(result):
    """November 2023, the month of docs/exemples/rapport_2023-11.*, quoted in the README."""
    dates = pd.to_datetime(result.clean["Transaction Date"])
    november = result.clean[(dates.dt.year == 2023) & (dates.dt.month == 11)]
    assert len(november) == 754
    assert november["Total Spent"].sum() == 6_650


def test_clean_rows_are_consistent(result):
    c = result.clean
    assert c[REQUIRED_COLUMNS].notna().all().all()
    assert (c["Quantity"] * c["Price Per Unit"] == c["Total Spent"]).all()
    assert (c["Item"].map(MENU_PRICES) == c["Price Per Unit"]).all()
    assert c["Transaction ID"].is_unique


def test_no_row_is_lost(raw, result):
    assert len(result.clean) + len(result.rejected) == len(raw)
