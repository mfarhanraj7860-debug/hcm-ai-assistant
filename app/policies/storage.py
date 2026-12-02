"""Storage boundary for original policy files."""

from typing import TypedDict
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

from app.config import get_settings


class PolicyFileRecord(TypedDict):
    file_id: str
    file_name: str
    file_size: int
    file_type: str
    content: bytes


async def save_policy_file(
    file_name: str,
    file_type: str,
    content: bytes,
    *,
    connection: psycopg.AsyncConnection | None = None,
) -> str:
    """Save an original policy file and return its storage ID."""

    file_id = uuid4()
    if connection is not None:
        await _insert_file(connection, file_id, file_name, file_type, content)
        return str(file_id)

    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
    ) as own_connection:
        await _insert_file(
            own_connection,
            file_id,
            file_name,
            file_type,
            content,
        )
    return str(file_id)


async def read_policy_file(
    file_id: str,
    *,
    connection: psycopg.AsyncConnection | None = None,
) -> PolicyFileRecord | None:
    """Read an original policy file by its storage ID."""

    if connection is not None:
        return await _select_file(connection, file_id)

    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
    ) as own_connection:
        return await _select_file(own_connection, file_id)


async def _insert_file(
    connection: psycopg.AsyncConnection,
    file_id: UUID,
    file_name: str,
    file_type: str,
    content: bytes,
) -> None:
    await connection.execute(
        """
        INSERT INTO policy_files (
            id, file_name, file_size, file_type, raw_content
        )
        VALUES (%s, %s, %s, %s, %s)
        """,
        (file_id, file_name, len(content), file_type, content),
    )


async def _select_file(
    connection: psycopg.AsyncConnection,
    file_id: str,
) -> PolicyFileRecord | None:
    async with connection.cursor(row_factory=dict_row) as cursor:
        await cursor.execute(
            """
            SELECT
                id::text AS file_id,
                file_name,
                file_size,
                file_type,
                raw_content AS content
            FROM policy_files
            WHERE id = %s
            """,
            (file_id,),
        )
        record = await cursor.fetchone()
    return record
