"""Monthly sales report."""

import argparse
from datetime import date

import pytest
from openpyxl import load_workbook

from demo_reprise_donnees import report
from demo_reprise_donnees.load import load, query
from demo_reprise_donnees.transform import clean

NOVEMBER = date(2023, 11, 1)


def test_default_month_is_the_month_just_ended_in_2023():
    assert report.default_month(date(2026, 12, 8)) == NOVEMBER
    assert report.default_month(date(2027, 1, 1)) == date(2023, 12, 1)


def test_parse_month():
    assert report.parse_month("2023-11") == NOVEMBER
    with pytest.raises(argparse.ArgumentTypeError):
        report.parse_month("novembre")


def plain(text: str) -> str:
    """Text with the French non-breaking spaces written as plain spaces."""
    return text.replace("\u202f", " ").replace("\u00a0", " ")


def test_french_number_formats():
    # Narrow no-break space between thousands, no-break space before %.
    assert report.fr_number(80041.5, 2) == "80\u202f041,50"
    assert report.fr_percent(0.2346) == "23,5\u00a0%"
    assert plain(report.fr_percent(-0.0553, signed=True)) == "−5,5 %"
    assert plain(report.fr_percent(0.0004, signed=True)) == "0,0 %"


@pytest.fixture
def sales(make_raw, test_conninfo, tmp_path):
    result = clean(make_raw(
        ("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-10-05"),
        ("T2", "Salad", "1", "5.0", "5.0", "Credit Card", "Takeaway", "2023-11-03"),
        ("T3", "Salad", "2", "5.0", "10.0", "UNKNOWN", "In-store", "2023-11-04"),
        ("T4", "Tea", "3", "1.5", "4.5", "Cash", "UNKNOWN", "2023-11-30"),
        ("T5", "Cookie", "1", "1.0", "1.0", "Digital Wallet", "Takeaway", "2023-12-01"),
    ))
    load(result.clean, result.rejected, conninfo=test_conninfo, target_dir=tmp_path)
    return test_conninfo


def test_figures_of_the_month(sales):
    november = report.build_report(NOVEMBER, sales)
    assert november.current == report.Indicators(sales_count=3, revenue=19.5, quantity=6, average_basket=6.5)
    assert november.previous == report.Indicators(sales_count=1, revenue=4.0, quantity=2, average_basket=4.0)
    assert november.changes()["revenue"] == pytest.approx(19.5 / 4 - 1)

    # Every day and every item is listed, sold or not.
    assert len(november.by_day) == 30
    assert november.by_day.loc[date(2023, 11, 30), "revenue"] == 4.5
    assert list(november.by_item.index[:2]) == ["Salad", "Tea"]
    assert len(november.by_item) == 8
    assert november.by_item["share"].sum() == pytest.approx(1)

    # Unknown values are counted apart, as on the dashboard.
    assert november.by_payment_method.loc[report.NOT_SET, "sales_count"] == 1
    assert november.by_location.loc[report.NOT_SET, "revenue"] == 4.5


def test_months_add_up_to_the_dashboard(sales):
    months = [report.build_report(date(2023, month, 1), sales).current for month in range(1, 13)]
    dashboard = query("SELECT sales_count, revenue, quantity FROM sales_kpis", conninfo=sales).iloc[0]
    assert sum(month.sales_count for month in months) == dashboard["sales_count"]
    assert sum(month.revenue for month in months) == pytest.approx(float(dashboard["revenue"]))
    assert sum(month.quantity for month in months) == dashboard["quantity"]


def test_key_points_are_written_from_the_figures(sales):
    points = [plain(point) for point in report.key_points(report.build_report(NOVEMBER, sales))]
    assert points == [
        "Le chiffre d'affaires augmente de 387,5 % par rapport à octobre : 19,50, pour 3 ventes.",
        "Salad est l'article qui rapporte le plus : 15,00, soit 76,9 % du chiffre d'affaires.",
        "Meilleur jour : le samedi 4 novembre, avec 10,00 de chiffre d'affaires.",
        "Le moyen de paiement n'est pas connu pour 1 des 3 ventes, et le lieu de vente pour 1.",
    ]


def test_report_files(sales, tmp_path):
    november = report.build_report(NOVEMBER, sales)
    assert len(report.pdf_document(november).pages) == 1

    pdf, xlsx = report.write_report(november, tmp_path)
    assert pdf.name == "rapport_2023-11.pdf"
    assert pdf.read_bytes().startswith(b"%PDF")
    book = load_workbook(xlsx)
    assert book.sheetnames == ["Synthèse", "Par jour", "Par article", "Par moyen de paiement",
                               "Par lieu de vente", "Ventes"]
    assert [cell.value for cell in book["Synthèse"][5]] == ["Ventes", 3, 1, 2]
    assert book["Ventes"].max_row == 1 + 3


def test_month_without_sales(sales, tmp_path):
    june = report.build_report(date(2023, 6, 1), sales)
    assert june.current == report.Indicators(sales_count=0, revenue=0, quantity=0, average_basket=None)
    assert june.changes()["revenue"] is None
    assert report.key_points(june) == ["Aucune vente n'est enregistrée sur le mois."]
    pdf, _ = report.write_report(june, tmp_path)
    assert pdf.exists()
