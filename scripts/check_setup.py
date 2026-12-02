"""Verify that the local PostgreSQL database accepts pgvector values."""

import os
import sys

from dotenv import load_dotenv
from psycopg import connect


def main() -> int:
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        print("ERROR: DATABASE_URL is not set. Copy .env.example to .env first.")
        return 1

    try:
        with connect(database_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT '[1,2,3]'::vector")
                cursor.fetchone()
    except Exception as error:
        print(f"ERROR: PostgreSQL or pgvector check failed: {error}")
        return 1

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
