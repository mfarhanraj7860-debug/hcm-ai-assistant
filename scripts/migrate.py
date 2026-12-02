"""Apply pending SQL migrations in filename order."""

import os
from pathlib import Path
import sys

from dotenv import load_dotenv
import psycopg


MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "db" / "migrations"


def main() -> int:
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        print("ERROR: DATABASE_URL is not set. Copy .env.example to .env first.")
        return 1

    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not migration_files:
        print("ERROR: No SQL migrations were found.")
        return 1

    try:
        with psycopg.connect(database_url) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    file_name TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            connection.commit()

            for migration_file in migration_files:
                with connection.transaction():
                    connection.execute(
                        "SELECT pg_advisory_xact_lock(hashtext(%s))",
                        ("hcm_ai_schema_migrations",),
                    )
                    applied = connection.execute(
                        "SELECT 1 FROM schema_migrations WHERE file_name = %s",
                        (migration_file.name,),
                    ).fetchone()
                    if applied:
                        print(f"SKIP {migration_file.name}")
                        continue

                    connection.execute(migration_file.read_text(encoding="utf-8"))
                    connection.execute(
                        "INSERT INTO schema_migrations (file_name) VALUES (%s)",
                        (migration_file.name,),
                    )
                    print(f"APPLY {migration_file.name}")
    except (OSError, psycopg.Error) as error:
        print(f"ERROR: Migration failed: {error}")
        return 1

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
