"""Tests for token-based identity resolution."""

import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app.auth import Identity, get_identity
from mock_server.main import app as mock_app


def resolve_identity(token: str | None) -> Identity:
    async def resolve() -> Identity:
        transport = httpx.ASGITransport(app=mock_app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://mock-backend",
        ) as client:
            return await get_identity(token, client=client)

    return asyncio.run(resolve())


def test_employee_token() -> None:
    identity = resolve_identity("employee")

    assert identity == Identity(
        user_id="employee-a1",
        company_id="company-a",
        role="employee",
    )


def test_credit_manager_token() -> None:
    identity = resolve_identity("credit-manager")

    assert identity == Identity(
        user_id="manager-a",
        company_id="company-a",
        role="credit_manager",
    )


def test_product_owner_token() -> None:
    identity = resolve_identity("product-owner")

    assert identity == Identity(
        user_id="product-owner",
        company_id="platform",
        role="product_owner",
    )


def test_bad_token_is_refused() -> None:
    with pytest.raises(HTTPException) as error:
        resolve_identity("not-a-real-token")

    assert error.value.status_code == 401
    assert error.value.detail == "Authentication token is invalid"


def test_expired_token_is_refused_with_clear_message() -> None:
    with pytest.raises(HTTPException) as error:
        resolve_identity("expired")

    assert error.value.status_code == 401
    assert error.value.detail == "Authentication token has expired"


def test_missing_token_is_refused() -> None:
    with pytest.raises(HTTPException) as error:
        resolve_identity(None)

    assert error.value.status_code == 401
    assert error.value.detail == "Authentication token is required"
