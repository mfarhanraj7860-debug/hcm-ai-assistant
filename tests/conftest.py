"""Test runtime settings shared by the suite."""

import asyncio
import os
from pathlib import Path
import sys

from dotenv import dotenv_values
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DATABASE_URL = os.environ.get("DATABASE_URL") or dotenv_values(
    PROJECT_ROOT / ".env"
).get("DATABASE_URL")
TEST_DATABASE_URL = None
if SOURCE_DATABASE_URL:
    source_name = conninfo_to_dict(SOURCE_DATABASE_URL).get("dbname")
    if not source_name:
        raise RuntimeError("DATABASE_URL must name a database for tests")
    test_name = source_name if source_name.endswith("_test") else f"{source_name}_test"
    TEST_DATABASE_URL = os.environ.get("HCM_TEST_DATABASE_URL") or make_conninfo(
        SOURCE_DATABASE_URL, dbname=test_name
    )
    if not conninfo_to_dict(TEST_DATABASE_URL).get("dbname", "").endswith("_test"):
        raise RuntimeError("Tests require a database name ending in _test")
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL


if sys.platform == "win32":
    # Psycopg's async connections require a selector loop on Windows.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def pytest_sessionstart() -> None:
    """Create and migrate an isolated database before integration tests run."""

    if TEST_DATABASE_URL is None:
        return
    database_name = conninfo_to_dict(TEST_DATABASE_URL)["dbname"]
    try:
        with psycopg.connect(
            make_conninfo(TEST_DATABASE_URL, dbname="postgres"),
            autocommit=True,
            connect_timeout=3,
        ) as connection:
            exists = connection.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (database_name,)
            ).fetchone()
            if exists is None:
                connection.execute(
                    sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name))
                )
    except psycopg.OperationalError:
        # Pure unit tests can still run when PostgreSQL is offline.
        return

    from scripts.migrate import main as migrate

    if migrate() != 0:
        raise RuntimeError("Could not migrate the isolated test database")
