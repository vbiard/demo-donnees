"""Keep the data dictionary in sync with the actual database schema."""

import re

from demo_reprise_donnees.config import PROJECT_DIR
from demo_reprise_donnees.load import load, query
from demo_reprise_donnees.transform import clean

DICTIONARY = (PROJECT_DIR / "docs" / "dictionnaire-de-donnees.md").read_text()


def section(table: str) -> str:
    """Text of the dictionary section describing the given table."""
    match = re.search(rf"^## `{table}`.*?(?=^## |\Z)", DICTIONARY, re.S | re.M)
    assert match, f"no section for table {table}"
    return match.group(0)


def test_every_column_and_constraint_is_documented(make_raw, test_conninfo, tmp_path):
    result = clean(make_raw())
    load(result.clean, result.rejected, conninfo=test_conninfo, target_dir=tmp_path)

    columns = query(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public'",
        conninfo=test_conninfo,
    )
    for table, column in columns.itertuples(index=False):
        assert f"`{column}`" in section(table), f"{table}.{column} is not documented"

    constraints = query(
        "SELECT conrelid::regclass::text AS table_name, conname FROM pg_constraint "
        "WHERE connamespace = 'public'::regnamespace AND contype IN ('c', 'f', 'u')",
        conninfo=test_conninfo,
    )
    for table, constraint in constraints.itertuples(index=False):
        assert f"`{constraint}`" in section(table), f"{constraint} is not documented"
