"""Daily import of the cash register exports."""

import shutil
from datetime import date

import psycopg
import pytest

from demo_reprise_donnees import imports
from demo_reprise_donnees.load import load, query
from demo_reprise_donnees.transform import clean

DAY = date(2023, 12, 3)  # an export with corrected, rejected and duplicate rows


def test_demo_date_keeps_the_day_in_2023():
    assert imports.demo_date(date(2026, 12, 7)) == date(2023, 12, 7)
    assert imports.demo_date(date(2028, 2, 29)) == date(2023, 2, 28)


def test_export_looks_like_the_source():
    export = imports.generate_export(DAY)
    assert list(export.columns) == imports.SOURCE_COLUMNS
    assert 25 <= len(export) <= 36
    assert export["Transaction ID"].str.startswith("TXN_231203").all()
    assert set(export["Transaction Date"]) <= {"2023-12-03", "ERROR"}
    # Defects of a real export: invalid values and a sale sent twice.
    assert export.isin(["", "ERROR", "UNKNOWN"]).any(axis=1).sum() >= 3
    assert export["Transaction ID"].duplicated().sum() == 1
    # The same day always gives the same file.
    assert export.equals(imports.generate_export(DAY))


def test_summary_agrees_in_french():
    assert imports._summary(35, 32, 1, 0, 2) == (
        "35 lignes : 32 chargées (dont 1 corrigée), 0 rejetée, 2 doublons écartés.")


@pytest.fixture
def loaded(make_raw, test_conninfo, tmp_path):
    result = clean(make_raw(("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05")))
    load(result.clean, result.rejected, conninfo=test_conninfo, target_dir=tmp_path)
    with psycopg.connect(test_conninfo) as connection:
        connection.execute("TRUNCATE import_log CASCADE")
    return test_conninfo


@pytest.fixture
def import_dir(tmp_path):
    folder = tmp_path / "imports"
    folder.mkdir()
    return folder


def log(conninfo):
    return query("SELECT * FROM import_log ORDER BY import_id", conninfo=conninfo)


def test_import_loads_valid_rows_and_sets_aside_the_others(loaded, import_dir):
    path = imports.write_export(DAY, import_dir)

    [result] = imports.import_all(import_dir, loaded)

    assert result.succeeded, result.message
    assert result.rows_read == len(imports.generate_export(DAY))
    assert result.rows_read == result.rows_loaded + result.rows_rejected + result.rows_duplicate
    assert result.rows_corrected > 0 and result.rows_rejected > 0 and result.rows_duplicate == 1
    assert query("SELECT count(*) AS n FROM sales", conninfo=loaded)["n"][0] == 1 + result.rows_loaded
    # The file is moved, and each row set aside is kept with its reason.
    assert not path.exists()
    assert result.file == import_dir / "traites" / path.name
    rejects = query("SELECT * FROM import_rejects", conninfo=loaded)
    assert len(rejects) == result.rows_rejected + result.rows_duplicate
    assert (rejects["reject_reason"] == imports.DUPLICATE_IN_FILE).sum() == 1
    assert rejects["reject_reason"].str.startswith("Non renseigné").sum() == result.rows_rejected
    entry = log(loaded).iloc[-1]
    assert entry["succeeded"] and entry["rows_loaded"] == result.rows_loaded


def test_reimporting_a_file_loads_nothing(loaded, import_dir):
    imports.write_export(DAY, import_dir)
    imports.import_all(import_dir, loaded)
    shutil.copy(import_dir / "traites" / imports.export_file_name(DAY), import_dir)

    [result] = imports.import_all(import_dir, loaded)

    assert result.rows_loaded == 0
    assert result.rows_duplicate == result.rows_read - result.rows_rejected
    # The first copy of the file is kept.
    assert len(list((import_dir / "traites").glob("*.csv"))) == 2


def test_a_file_in_another_format_is_set_aside(loaded, import_dir):
    (import_dir / "autre.csv").write_text("Date,Article\n2023-12-03,Coffee\n")

    [result] = imports.import_all(import_dir, loaded)

    assert not result.succeeded
    assert "colonnes absentes" in result.message
    assert result.file == import_dir / "erreurs" / "autre.csv"
    assert not log(loaded).iloc[-1]["succeeded"]


def test_a_refused_file_loads_nothing(loaded, import_dir):
    export = imports.generate_export(DAY)
    export.loc[0, "Transaction Date"] = "2024-01-01"  # outside the demonstration period
    export.to_csv(import_dir / "caisse.csv", index=False)

    [result] = imports.import_all(import_dir, loaded)

    assert not result.succeeded
    assert "sales_date_in_demo_period" in result.message
    assert query("SELECT count(*) AS n FROM sales", conninfo=loaded)["n"][0] == 1
    assert query("SELECT count(*) AS n FROM import_rejects", conninfo=loaded)["n"][0] == 0
