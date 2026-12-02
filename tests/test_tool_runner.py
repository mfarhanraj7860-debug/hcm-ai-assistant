"""Tests for tool validation, credits, execution, and audit behavior."""

import asyncio
from pathlib import Path
import shutil
from typing import Any
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
import pytest

import app.credits.rules as credit_rules
import app.policies as policies
import app.tools.runner as runner
from app.auth import Identity, Role
from app.config import get_settings
from app.connectors.mock import MockCreditConnector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EMPLOYEE = Identity(
    user_id="employee-a1",
    company_id="company-a",
    role=Role.EMPLOYEE,
)
NO_CREDITS = Identity(
    user_id="employee-a2",
    company_id="company-a",
    role=Role.EMPLOYEE,
)


@pytest.fixture
def tool_store(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> MockCreditConnector:
    for filename in ("companies.json", "employee_credits.json", "price_list.json"):
        shutil.copy(PROJECT_ROOT / "mock_data" / filename, tmp_path / filename)
    (tmp_path / "credit_ledger.jsonl").touch()
    connector = MockCreditConnector(tmp_path)
    connector.save_employee_balance(EMPLOYEE.user_id, 10)
    connector.save_employee_balance(NO_CREDITS.user_id, 0)
    monkeypatch.setattr(credit_rules, "get_credit_connector", lambda: connector)
    return connector


def run_tool(user: Identity, name: str, inputs: dict[str, Any]):
    return asyncio.run(runner.run_tool(user, name, inputs))


def tool_audit_records() -> list[dict[str, Any]]:
    with psycopg.connect(
        get_settings().database_url,
        row_factory=dict_row,
    ) as connection:
        return connection.execute(
            """
            SELECT action, result, details
            FROM audit_records
            WHERE event_type = 'tool_call'
            ORDER BY id DESC
            """
        ).fetchall()


def test_runner_refuses_unknown_tool(tool_store: MockCreditConnector) -> None:
    del tool_store

    with pytest.raises(runner.UnknownToolError, match="not allowed"):
        run_tool(EMPLOYEE, "read_any_database", {})

    record = tool_audit_records()[0]
    assert record["action"] == "read_any_database"
    assert record["result"] == "denied"


def test_runner_does_not_charge_when_tool_fails(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = tool_store.get_employee_balance(EMPLOYEE.user_id)

    async def fail_search(*_: Any, **__: Any) -> list:
        raise RuntimeError("tool failed")

    monkeypatch.setattr(policies, "search_policies", fail_search)

    with pytest.raises(RuntimeError, match="tool failed"):
        run_tool(EMPLOYEE, "search_policies", {"question": "leave"})

    assert tool_store.get_employee_balance(EMPLOYEE.user_id) == before
    assert tool_store.get_ledger_entries() == []


def test_runner_does_not_run_without_enough_credits(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    async def track_search(*_: Any, **__: Any) -> list:
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(policies, "search_policies", track_search)

    with pytest.raises(runner.ToolCreditError, match="Not enough"):
        run_tool(NO_CREDITS, "search_policies", {"question": "leave"})

    assert called is False
    assert tool_store.get_ledger_entries() == []


def test_runner_charges_exactly_once_after_success(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def successful_search(*_: Any, **__: Any) -> list:
        return [
            {
                "text": "Employees receive leave.",
                "policy_id": str(uuid4()),
                "policy_name": "Leave",
                "version": 1,
                "page_number": 2,
                "similarity": 0.99,
            }
        ]

    monkeypatch.setattr(policies, "search_policies", successful_search)

    output = run_tool(EMPLOYEE, "search_policies", {"question": "leave"})
    ledger = tool_store.get_ledger_entries()

    assert output["found"] is True
    assert output["results"][0]["source"]["page_number"] == 2
    assert len(ledger) == 1
    assert ledger[0]["type"] == "charged"
    assert ledger[0]["amount"] == 2
    assert tool_store.get_employee_balance(EMPLOYEE.user_id)["balance"] == 8


def test_identity_fields_in_inputs_are_ignored(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_user: Identity | None = None

    async def inspect_user(user: Identity, *_: Any, **__: Any) -> list:
        nonlocal seen_user
        seen_user = user
        return []

    monkeypatch.setattr(policies, "search_policies", inspect_user)

    output = run_tool(
        EMPLOYEE,
        "search_policies",
        {
            "question": "leave",
            "user_id": "employee-b1",
            "company_id": "company-b",
            "role": "product_owner",
        },
    )

    assert output == {
        "found": False,
        "message": "No source found",
        "results": [],
    }
    assert seen_user == EMPLOYEE
    assert tool_store.get_ledger_entries()[0]["user_id"] == EMPLOYEE.user_id


def test_tool_output_text_is_not_written_to_audit(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = b"private-original-file-text"
    policy_id = str(uuid4())

    async def document(*_: Any, **__: Any) -> dict[str, Any]:
        return {
            "id": policy_id,
            "name": "Private",
            "version": 1,
            "file_name": "private.pdf",
            "file_type": "application/pdf",
            "content": secret,
        }

    monkeypatch.setattr(policies, "get_policy_document", document)

    output = run_tool(
        EMPLOYEE,
        "get_policy_document",
        {"policy_id": policy_id},
    )
    records = tool_audit_records()

    assert output["content"] == secret
    assert secret.decode() not in str(records)
    assert records[0]["details"] == {
        "tool_name": "get_policy_document",
        "result": "success",
        "price_level": "Standard",
    }


def test_invalid_inputs_do_not_charge(
    tool_store: MockCreditConnector,
) -> None:
    with pytest.raises(runner.ToolInputError):
        run_tool(EMPLOYEE, "search_policies", {"question": "   "})

    assert tool_store.get_ledger_entries() == []


def test_runner_enforces_timeout(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def slow_search(*_: Any, **__: Any) -> list:
        await asyncio.sleep(0.05)
        return []

    monkeypatch.setattr(policies, "search_policies", slow_search)
    monkeypatch.setattr(get_settings(), "tool_timeout_seconds", 0.001)

    with pytest.raises(runner.ToolTimeoutError):
        run_tool(EMPLOYEE, "search_policies", {"question": "leave"})

    assert tool_store.get_ledger_entries() == []


def test_runner_enforces_call_limit_per_request(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def empty_search(*_: Any, **__: Any) -> list:
        return []

    monkeypatch.setattr(policies, "search_policies", empty_search)
    monkeypatch.setattr(get_settings(), "tool_call_limit_per_request", 1)

    async def call_twice() -> None:
        await runner.run_tool(EMPLOYEE, "search_policies", {"question": "leave"})
        with pytest.raises(runner.ToolCallLimitError):
            await runner.run_tool(
                EMPLOYEE,
                "search_policies",
                {"question": "leave"},
            )

    asyncio.run(call_twice())

    assert len(tool_store.get_ledger_entries()) == 1


def test_runner_denies_unknown_role_before_execution(
    tool_store: MockCreditConnector,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False
    unknown_user = Identity.model_construct(
        user_id="unknown-user",
        company_id="company-a",
        role="unknown",
    )

    async def track_search(*_: Any, **__: Any) -> list:
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(policies, "search_policies", track_search)

    with pytest.raises(runner.ToolPermissionError):
        run_tool(unknown_user, "search_policies", {"question": "leave"})

    assert called is False
    assert tool_store.get_ledger_entries() == []
