import os
from pathlib import Path

from dotenv import load_dotenv
from psycopg.conninfo import make_conninfo

PROJECT_DIR = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_DIR / ".env")


def database_conninfo(dbname: str | None = None) -> str:
    """Connection string to the target PostgreSQL database, built from .env."""
    return make_conninfo(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=dbname or os.environ["POSTGRES_DB"],
    )


APP_ROLE = "cafe_app"


def app_role_password() -> str:
    """Password of the database role used by the Appsmith application."""
    return os.environ["APP_DB_PASSWORD"]
