"""Write sanitized audit events to PostgreSQL."""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.config import get_settings


SENSITIVE_KEYS = {
    "api_key",
    "authorization",
    "client_secret",
    "password",
    "secret",
    "token",
}


async def log_event(
    *,
    request_id: UUID,
    user_id: str,
    company_id: str,
    role: str,
    event_type: str,
    action: str,
    result: str,
    details: Mapping[str, Any] | None = None,
) -> None:
    """Append one sanitized audit event."""

    clean_details = _clean_value(dict(details or {}))
    settings = get_settings()

    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        connect_timeout=5,
    ) as connection:
        await connection.execute(
            """
            INSERT INTO audit_records (
                request_id,
                user_id,
                company_id,
                role,
                event_type,
                action,
                result,
                details
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                request_id,
                user_id,
                company_id,
                role,
                event_type,
                action,
                result,
                Jsonb(clean_details),
            ),
        )


def _clean_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): _clean_value(item)
            for key, item in value.items()
            if not _is_sensitive_key(str(key))
        }
    if isinstance(value, list):
        return [_clean_value(item) for item in value]
    if isinstance(value, tuple):
        return [_clean_value(item) for item in value]
    return value


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return normalized in SENSITIVE_KEYS or normalized.endswith(
        ("_api_key", "_password", "_secret", "_token")
    )
