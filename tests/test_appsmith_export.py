"""Checks on the versioned Appsmith application export."""

import json
import re

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from demo_reprise_donnees.appsmith import APP_FILE
from demo_reprise_donnees.config import APP_ROLE, app_role_password
from demo_reprise_donnees.load import load
from demo_reprise_donnees.transform import clean

EXPORT = json.loads(APP_FILE.read_text())
QUERIES = [
    action["unpublishedAction"]
    for action in EXPORT["actionList"]
    if action["pluginType"] == "DB"
]


def test_export_contains_the_pages():
    pages = [page["unpublishedPage"]["name"] for page in EXPORT["pageList"]]
    assert pages == ["Tableau de bord", "Ventes", "Nouvelle vente", "Sauvegardes", "Imports"]


def test_export_contains_no_credentials():
    text = APP_FILE.read_text().lower()
    assert "password" not in text
    assert "authentication" not in text


def test_writes_go_only_to_sales():
    writes = [q for q in QUERIES if re.match(r"\s*(insert|update|delete)", q["actionConfiguration"]["body"], re.I)]
    assert {q["name"] for q in writes} == {"UpdateSale", "InsertSale"}
    for query in writes:
        assert re.match(r"\s*(insert into|update) sales\b", query["actionConfiguration"]["body"], re.I)


@pytest.fixture
def app_connection(make_raw, test_conninfo, tmp_path):
    result = clean(make_raw(("T1", "Coffee", "2", "2.0", "4.0", "Cash", "In-store", "2023-01-05")))
    load(result.clean, result.rejected, conninfo=test_conninfo, target_dir=tmp_path)
    params = conninfo_to_dict(test_conninfo) | {"user": APP_ROLE, "password": app_role_password()}
    with psycopg.connect(make_conninfo(**params)) as connection:
        yield connection


@pytest.mark.parametrize(
    "query",
    [q for q in QUERIES if "{{" not in q["actionConfiguration"]["body"]],
    ids=lambda q: f"{q['pageId']}/{q['name']}",
)
def test_read_queries_run_with_the_application_role(app_connection, query):
    app_connection.execute(query["actionConfiguration"]["body"]).fetchall()
