"""Integration tests for append-only PostgreSQL audit records."""

import asyncio
from typing import Any
from uuid import UUID, uuid4

import httpx
import psycopg
import pytest
from fastapi import Request
from psycopg.rows import dict_row

import app.audit.middleware as audit_middleware
import app.auth.dependencies as auth_dependencies
from app.audit import log_event
from app.auth import Identity, Role, get_current_user
from app.auth.service import get_identity
from app.config import get_settings
from app.main import app
from mock_server.main import app as mock_app


def request_app(
    path: str,
    *,
    user: Identity | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    async def request() -> httpx.Response:
        if user is not None:
            async def override_current_user(request: Request) -> Identity:
                request.state.identity = user
                return user

            app.dependency_overrides[get_current_user] = override_current_user

        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        try:
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://app",
            ) as client:
                return await client.get(path, headers=headers)
        finally:
            app.dependency_overrides.clear()

    return asyncio.run(request())


def fetch_record(request_id: str) -> dict[str, Any]:
    with psycopg.connect(
        get_settings().database_url,
        row_factory=dict_row,
    ) as connection:
        record = connection.execute(
            "SELECT * FROM audit_records WHERE request_id = %s",
            (request_id,),
        ).fetchone()

    assert record is not None
    return record


def test_request_creates_audit_record() -> None:
    user = Identity(
        user_id="manager-a",
        company_id="company-a",
        role=Role.CREDIT_MANAGER,
    )

    response = request_app("/test/credit-manager", user=user)
    record = fetch_record(response.headers["X-Request-ID"])

    assert response.status_code == 200
    assert record["user_id"] == "manager-a"
    assert record["company_id"] == "company-a"
    assert record["role"] == "credit_manager"
    assert record["event_type"] == "http_request"
    assert record["action"] == "/test/credit-manager"
    assert record["result"] == "success"
    assert record["details"] == {"method": "GET", "status_code": 200}


def test_permission_denial_creates_denied_record() -> None:
    user = Identity(
        user_id="employee-a",
        company_id="company-a",
        role=Role.EMPLOYEE,
    )

    response = request_app("/test/credit-manager", user=user)
    record = fetch_record(response.headers["X-Request-ID"])

    assert response.status_code == 403
    assert record["user_id"] == "employee-a"
    assert record["event_type"] == "permission_denied"
    assert record["result"] == "denied"
    assert record["details"]["status_code"] == 403


def test_bad_token_creates_failed_login_without_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_token = "private-bad-token-value"

    async def verify_with_mock(token: str | None) -> Identity:
        transport = httpx.ASGITransport(app=mock_app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://mock-backend",
        ) as client:
            return await get_identity(token, client=client)

    monkeypatch.setattr(auth_dependencies, "get_identity", verify_with_mock)

    response = request_app(
        "/test/credit-manager",
        headers={"Authorization": f"Bearer {bad_token}"},
    )
    record = fetch_record(response.headers["X-Request-ID"])

    assert response.status_code == 401
    assert record["user_id"] == ""
    assert record["company_id"] == ""
    assert record["role"] == ""
    assert record["event_type"] == "failed_login"
    assert record["result"] == "denied"
    assert bad_token not in str(record)


def test_sensitive_detail_keys_are_removed() -> None:
    request_id = uuid4()
    secret = "must-not-be-stored"

    asyncio.run(
        log_event(
            request_id=request_id,
            user_id="employee-a",
            company_id="company-a",
            role="employee",
            event_type="test",
            action="sanitize",
            result="success",
            details={
                "safe": "kept",
                "token": secret,
                "nested": {"password": secret, "safe": "also kept"},
            },
        )
    )
    record = fetch_record(str(request_id))

    assert record["details"] == {
        "safe": "kept",
        "nested": {"safe": "also kept"},
    }
    assert secret not in str(record)


def test_update_and_delete_are_blocked_by_postgres() -> None:
    request_id = uuid4()
    asyncio.run(
        log_event(
            request_id=request_id,
            user_id="employee-a",
            company_id="company-a",
            role="employee",
            event_type="test",
            action="append-only",
            result="success",
        )
    )
    record = fetch_record(str(request_id))

    with psycopg.connect(get_settings().database_url, autocommit=True) as connection:
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            connection.execute(
                "UPDATE audit_records SET action = 'changed' WHERE id = %s",
                (record["id"],),
            )

        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            connection.execute(
                "DELETE FROM audit_records WHERE id = %s",
                (record["id"],),
            )


def test_request_fails_safely_when_audit_write_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fail_to_write(**_: Any) -> None:
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(audit_middleware, "log_event", fail_to_write)

    response = request_app("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "Request could not be audited"}
