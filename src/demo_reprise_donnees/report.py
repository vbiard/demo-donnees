"""Monthly sales report, as a PDF and an Excel workbook.

The report of a month gives the headline indicators of the dashboard, compared
with the previous month, and their breakdown by day, item, payment method and
location. The figures are computed from the sales of the month with the same
definitions as the dashboard views (db/app.sql): over the twelve months of the
year, they add up to the figures of the dashboard.

- PDF: one page to read, with two charts (templates/report.html).
- Excel: the same figures in tables, and the list of the sales of the month,
  to filter or reuse.

As the demonstration data covers 2023, the report written at the start of a
month covers the month just ended, in 2023.
"""

import argparse
import base64
import io
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import pandas as pd
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from matplotlib.ticker import FuncFormatter, MaxNLocator
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from weasyprint import HTML

from demo_reprise_donnees.config import PROJECT_DIR
from demo_reprise_donnees.imports import demo_date
from demo_reprise_donnees.load import query
from demo_reprise_donnees.reference import LOCATIONS, MENU_PRICES, PAYMENT_METHODS

REPORT_DIR = PROJECT_DIR / "reports"
TEMPLATE_DIR = Path(__file__).parent / "templates"
PARIS = ZoneInfo("Europe/Paris")
NOT_SET = "Non renseigné"

MONTH_NAMES = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
               "août", "septembre", "octobre", "novembre", "décembre"]
DAY_NAMES = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

ACCENT = "#1b64be"  # titles, rules and table headers
SERIES = "#257de0"  # bars
WEEKEND = "#f47230"  # bars of Saturdays and Sundays
GRID = "#e3e6e8"
TEXT = "#4a5257"


# Months --------------------------------------------------------------------------


def next_month(month: date) -> date:
    return (month.replace(day=1) + timedelta(days=32)).replace(day=1)


def previous_month(month: date) -> date:
    return (month.replace(day=1) - timedelta(days=1)).replace(day=1)


def default_month(today: date) -> date:
    """Month just ended, in the year of the demonstration data."""
    return demo_date(previous_month(today))


def parse_month(value: str) -> date:
    """First day of a month written YYYY-MM."""
    try:
        return date.fromisoformat(f"{value}-01")
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a month as YYYY-MM: {value}") from None


def month_label(month: date) -> str:
    return f"{MONTH_NAMES[month.month - 1]} {month.year}"


def file_stem(month: date) -> str:
    return f"rapport_{month:%Y-%m}"


# French number formats -----------------------------------------------------------

NARROW_SPACE = "\u202f"  # thousands separator, as in French typography
NO_BREAK_SPACE = "\u00a0"  # before %


def fr_number(value: float, decimals: int = 0) -> str:
    """1234.5 -> '1 234,50' with decimals=2."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", NARROW_SPACE).replace(".", ",")


def fr_percent(value: float, decimals: int = 1, signed: bool = False) -> str:
    """0.123 -> '12,3 %'; with signed, '+12,3 %' or '−12,3 %'."""
    text = fr_number(abs(value) * 100, decimals) + NO_BREAK_SPACE + "%"
    if not signed or round(value * 100, decimals) == 0:
        return text
    return ("+" if value > 0 else "−") + text


# Figures -------------------------------------------------------------------------


@dataclass
class Indicators:
    """Headline indicators, defined as in the sales_kpis view."""

    sales_count: int
    revenue: float
    quantity: int
    average_basket: float | None


def indicators(sales: pd.DataFrame) -> Indicators:
    return Indicators(
        sales_count=len(sales),
        revenue=round(float(sales["total_amount"].sum()), 2),
        quantity=int(sales["quantity"].sum()),
        average_basket=round(float(sales["total_amount"].mean()), 2) if len(sales) else None,
    )


def change(current: float | None, previous: float | None) -> float | None:
    """Relative change from the previous value; None when it cannot be computed."""
    if current is None or not previous:
        return None
    return current / previous - 1


def month_sales(month: date, conninfo: str | None = None) -> pd.DataFrame:
    """Sales of the month, oldest first."""
    sales = query(
        "SELECT transaction_date, source_transaction_id, item, quantity, unit_price, total_amount, "
        "coalesce(payment_method, %s) AS payment_method, coalesce(location, %s) AS location "
        "FROM sales WHERE transaction_date >= %s AND transaction_date < %s "
        "ORDER BY transaction_date, sale_id",
        (NOT_SET, NOT_SET, month, next_month(month)),
        conninfo=conninfo,
    )
    return sales.astype({"quantity": int, "unit_price": float, "total_amount": float})


def breakdown(sales: pd.DataFrame, column: str, categories: list) -> pd.DataFrame:
    """Sales, revenue, quantity and share of revenue for each category.

    Every category is listed, sold or not; "Non renseigné" only when it has sales.
    """
    table = sales.groupby(column).agg(
        sales_count=("total_amount", "size"),
        revenue=("total_amount", "sum"),
        quantity=("quantity", "sum"),
    )
    extra = [value for value in table.index if value not in categories]
    table = table.reindex(list(categories) + extra, fill_value=0)
    total = table["revenue"].sum()
    table["share"] = table["revenue"] / total if total else 0.0
    table["revenue"] = table["revenue"].round(2)
    table.index.name = column
    return table


@dataclass
class Report:
    month: date
    generated_at: datetime
    sales: pd.DataFrame
    current: Indicators
    previous: Indicators
    by_day: pd.DataFrame
    by_item: pd.DataFrame
    by_payment_method: pd.DataFrame
    by_location: pd.DataFrame

    @property
    def previous_month(self) -> date:
        return previous_month(self.month)

    def changes(self) -> dict[str, float | None]:
        return {name: change(getattr(self.current, name), getattr(self.previous, name))
                for name in ("sales_count", "revenue", "quantity", "average_basket")}


def build_report(month: date, conninfo: str | None = None) -> Report:
    """Figures of the month and of the previous month, read from the database."""
    month = month.replace(day=1)
    sales = month_sales(month, conninfo)
    days = [month + timedelta(days=offset) for offset in range((next_month(month) - month).days)]
    by_item = breakdown(sales, "item", list(MENU_PRICES)).sort_values("revenue", ascending=False, kind="stable")
    return Report(
        month=month,
        generated_at=datetime.now(UTC).astimezone(PARIS),
        sales=sales,
        current=indicators(sales),
        previous=indicators(month_sales(previous_month(month), conninfo)),
        by_day=breakdown(sales, "transaction_date", days),
        by_item=by_item,
        by_payment_method=breakdown(sales, "payment_method", PAYMENT_METHODS),
        by_location=breakdown(sales, "location", LOCATIONS),
    )


# Charts --------------------------------------------------------------------------


def _chart_style() -> dict:
    return {
        "font.family": ["Inter", "DejaVu Sans"],
        "font.size": 8,
        "text.color": TEXT,
        "axes.labelcolor": TEXT,
        "xtick.color": TEXT,
        "ytick.color": TEXT,
        "axes.edgecolor": GRID,
        "svg.fonttype": "path",
        "svg.hashsalt": "report",
    }


def _svg_data_uri(figure) -> str:
    buffer = io.BytesIO()
    figure.savefig(buffer, format="svg", metadata={"Date": None}, transparent=True)
    plt.close(figure)
    return "data:image/svg+xml;base64," + base64.b64encode(buffer.getvalue()).decode()


def _amount_axis(axis) -> None:
    axis.set_major_formatter(FuncFormatter(lambda value, _: fr_number(value)))
    axis.set_major_locator(MaxNLocator(nbins=4))


def _clean_axes(axes, grid_axis: str) -> None:
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.grid(axis=grid_axis, color=GRID, linewidth=0.6)
    axes.set_axisbelow(True)
    axes.tick_params(length=0)


def revenue_by_day_chart(report: Report) -> str:
    with plt.rc_context(_chart_style()):
        figure, axes = plt.subplots(figsize=(7.1, 2.0), layout="constrained")
        days = [day.day for day in report.by_day.index]
        colors = [SERIES if day.weekday() < 5 else WEEKEND for day in report.by_day.index]
        axes.bar(days, report.by_day["revenue"], color=colors, width=0.72)
        axes.set_xticks([1, 5, 10, 15, 20, 25, days[-1]])
        axes.set_xlim(0.3, days[-1] + 0.7)
        _amount_axis(axes.yaxis)
        _clean_axes(axes, "y")
        return _svg_data_uri(figure)


def revenue_by_item_chart(report: Report) -> str:
    table = report.by_item.iloc[::-1]
    with plt.rc_context(_chart_style()):
        figure, axes = plt.subplots(figsize=(3.4, 2.55), layout="constrained")
        bars = axes.barh(table.index, table["revenue"], color=SERIES, height=0.66)
        axes.bar_label(bars, labels=[fr_number(value) for value in table["revenue"]], padding=3, fontsize=7.5)
        axes.set_xlim(0, max(table["revenue"].max(), 1) * 1.2)
        axes.xaxis.set_visible(False)
        axes.spines["bottom"].set_visible(False)
        _clean_axes(axes, "x")
        axes.grid(False)
        return _svg_data_uri(figure)


# PDF -----------------------------------------------------------------------------


def _day_label(day: date) -> str:
    return f"{DAY_NAMES[day.weekday()]} {day.day}{'er' if day.day == 1 else ''} {MONTH_NAMES[day.month - 1]}"


def key_points(report: Report) -> list[str]:
    """Sentences summing up the month, written from the figures."""
    current = report.current
    if not current.sales_count:
        return ["Aucune vente n'est enregistrée sur le mois."]
    previous = MONTH_NAMES[report.previous_month.month - 1]
    revenue_change = report.changes()["revenue"]
    if revenue_change is None:
        trend = "Le chiffre d'affaires du mois"
    elif round(revenue_change, 3) == 0:
        trend = f"Le chiffre d'affaires est stable par rapport à {previous}"
    else:
        verb = "augmente" if revenue_change > 0 else "baisse"
        trend = f"Le chiffre d'affaires {verb} de {fr_percent(revenue_change)} par rapport à {previous}"
    points = [f"{trend} : {fr_number(current.revenue, 2)}, pour {fr_number(current.sales_count)} ventes."]

    item, top = report.by_item.index[0], report.by_item.iloc[0]
    points.append(f"{item} est l'article qui rapporte le plus : {fr_number(top['revenue'], 2)}, "
                  f"soit {fr_percent(top['share'])} du chiffre d'affaires.")

    day = report.by_day["revenue"].idxmax()
    points.append(f"Meilleur jour : le {_day_label(day)}, avec "
                  f"{fr_number(report.by_day['revenue'].max(), 2)} de chiffre d'affaires.")

    unknown = [(label, int(table["sales_count"].get(NOT_SET, 0)))
               for label, table in (("le moyen de paiement", report.by_payment_method),
                                    ("le lieu de vente", report.by_location))]
    unknown = [(label, count) for label, count in unknown if count]
    if unknown:
        (label, count), *others = unknown
        sentence = (f"{label.capitalize()} n'est pas connu pour {fr_number(count)} "
                    f"des {fr_number(current.sales_count)} ventes")
        for label, count in others:
            sentence += f", et {label} pour {fr_number(count)}"
        points.append(sentence + ".")
    return points


def report_html(report: Report) -> str:
    environment = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=True,
                              undefined=StrictUndefined)
    environment.filters["number"] = fr_number
    environment.filters["percent"] = fr_percent
    last_day = next_month(report.month) - timedelta(days=1)
    return environment.get_template("report.html").render(
        report=report,
        title=f"Rapport mensuel des ventes : {month_label(report.month)}",
        month=month_label(report.month).capitalize(),
        period=f"Du 1er au {last_day.day} {month_label(report.month)}",
        previous=MONTH_NAMES[report.previous_month.month - 1],
        changes=report.changes(),
        key_points=key_points(report),
        day_chart=revenue_by_day_chart(report),
        item_chart=revenue_by_item_chart(report),
        tables=[("Par moyen de paiement", report.by_payment_method),
                ("Par lieu de vente", report.by_location)],
    )


def pdf_document(report: Report):
    """The report laid out by WeasyPrint, before writing (its pages can be counted)."""
    return HTML(string=report_html(report), base_url=str(TEMPLATE_DIR)).render()


# Excel ---------------------------------------------------------------------------

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor=ACCENT.lstrip("#"))
COUNT, AMOUNT, PERCENT, DAY = "#,##0", "#,##0.00", "0.0%", "DD/MM/YYYY"
CHANGE = "+0.0%;-0.0%;0.0%"


def _table(sheet, top: int, columns: list[tuple[str, str | None, int]], rows: list[tuple]) -> None:
    """Write a table: a header line, then rows; columns are (title, format, width)."""
    for index, (title, _, width) in enumerate(columns, start=1):
        cell = sheet.cell(row=top, column=index, value=title)
        cell.font, cell.fill = HEADER_FONT, HEADER_FILL
        cell.alignment = Alignment(horizontal="left" if index == 1 else "right", vertical="center")
        sheet.column_dimensions[get_column_letter(index)].width = max(
            width, sheet.column_dimensions[get_column_letter(index)].width or 0)
    for offset, row in enumerate(rows, start=1):
        for index, value in enumerate(row, start=1):
            cell = sheet.cell(row=top + offset, column=index, value=value)
            number_format = columns[index - 1][1]
            if number_format:
                cell.number_format = number_format


def _breakdown_sheet(workbook: Workbook, title: str, label: str, table: pd.DataFrame,
                     with_quantity: bool = False) -> None:
    sheet = workbook.create_sheet(title)
    columns = [(label, None, 22), ("Ventes", COUNT, 10), ("Chiffre d'affaires", AMOUNT, 18)]
    if with_quantity:
        columns.append(("Quantité vendue", COUNT, 16))
    columns.append(("Part du chiffre d'affaires", PERCENT, 24))
    rows = []
    for name, line in table.iterrows():
        values = [name, int(line["sales_count"]), float(line["revenue"])]
        if with_quantity:
            values.append(int(line["quantity"]))
        rows.append((*values, float(line["share"])))
    _table(sheet, 1, columns, rows)
    sheet.freeze_panes = "A2"


def workbook(report: Report) -> Workbook:
    book = Workbook()
    book.properties.title = f"Rapport mensuel des ventes : {month_label(report.month)}"
    book.properties.creator = "demo-reprise-donnees"

    summary = book.active
    summary.title = "Synthèse"
    summary["A1"] = book.properties.title
    summary["A1"].font = Font(bold=True, size=14)
    summary["A2"] = f"Généré le {report.generated_at:%d/%m/%Y à %H:%M}"
    summary["A2"].font = Font(italic=True, color="666666")
    current, previous = report.current, report.previous
    changes = report.changes()
    _table(summary, 4, [
        ("Indicateur", None, 30),
        (month_label(report.month).capitalize(), AMOUNT, 18),
        (month_label(report.previous_month).capitalize(), AMOUNT, 18),
        ("Évolution", CHANGE, 12),
    ], [
        ("Ventes", current.sales_count, previous.sales_count, changes["sales_count"]),
        ("Chiffre d'affaires", current.revenue, previous.revenue, changes["revenue"]),
        ("Montant moyen d'une vente", current.average_basket, previous.average_basket,
         changes["average_basket"]),
        ("Articles vendus", current.quantity, previous.quantity, changes["quantity"]),
    ])
    for row in (5, 8):  # counts, without decimals
        for column in ("B", "C"):
            summary[f"{column}{row}"].number_format = COUNT

    by_day = book.create_sheet("Par jour")
    _table(by_day, 1, [("Date", DAY, 12), ("Ventes", COUNT, 10), ("Chiffre d'affaires", AMOUNT, 18),
                       ("Articles vendus", COUNT, 16)],
           [(day, int(line["sales_count"]), float(line["revenue"]), int(line["quantity"]))
            for day, line in report.by_day.iterrows()])
    by_day.freeze_panes = "A2"
    chart = BarChart()
    chart.title = "Chiffre d'affaires par jour"
    chart.legend = None
    chart.height, chart.width = 7.5, 18
    last = len(report.by_day) + 1
    chart.add_data(Reference(by_day, min_col=3, min_row=1, max_row=last), titles_from_data=True)
    chart.set_categories(Reference(by_day, min_col=1, min_row=2, max_row=last))
    chart.x_axis.number_format = "DD"
    by_day.add_chart(chart, "F2")

    _breakdown_sheet(book, "Par article", "Article", report.by_item, with_quantity=True)
    _breakdown_sheet(book, "Par moyen de paiement", "Moyen de paiement", report.by_payment_method)
    _breakdown_sheet(book, "Par lieu de vente", "Lieu de vente", report.by_location)

    sales = book.create_sheet("Ventes")
    _table(sales, 1, [
        ("Date", DAY, 12), ("Transaction", None, 16), ("Article", None, 12), ("Quantité", COUNT, 10),
        ("Prix unitaire", AMOUNT, 13), ("Montant", AMOUNT, 11), ("Moyen de paiement", None, 19),
        ("Lieu de vente", None, 15),
    ], list(report.sales.itertuples(index=False, name=None)))
    sales.freeze_panes = "A2"
    sales.auto_filter.ref = f"A1:H{len(report.sales) + 1}"
    return book


# Files and command ---------------------------------------------------------------


def write_report(report: Report, report_dir: Path = REPORT_DIR) -> tuple[Path, Path]:
    """Write the PDF and the Excel workbook of the report; return their paths."""
    report_dir.mkdir(parents=True, exist_ok=True)
    pdf = report_dir / f"{file_stem(report.month)}.pdf"
    xlsx = report_dir / f"{file_stem(report.month)}.xlsx"
    pdf_document(report).write_pdf(pdf)
    workbook(report).save(xlsx)
    return pdf, xlsx


def main() -> None:
    """Command monthly-report."""
    parser = argparse.ArgumentParser(description="Write the monthly sales report, as a PDF and an Excel workbook.")
    parser.add_argument("--month", type=parse_month,
                        help="month to report, as YYYY-MM (default: the month just ended, in 2023)")
    args = parser.parse_args()
    report = build_report(args.month or default_month(datetime.now(UTC).date()))
    pdf, xlsx = write_report(report)
    print(f"Report written: {pdf.relative_to(PROJECT_DIR)}, {xlsx.relative_to(PROJECT_DIR)} "
          f"({report.current.sales_count} sales, revenue {report.current.revenue:.2f})")
