"""Tests for credit data access and business rules."""

import asyncio
from copy import deepcopy
from pathlib import Path
import shutil
from typing import Any

import pytest

import app.credits.rules as credit_rules
from app.auth import Identity, Role
from app.connectors.mock import MockCreditConnector
from app.credits import (
    AlreadyRefunded,
    InsufficientCredits,
    InvalidAmount,
    PermissionDenied,
    PriceNotFound,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMPANY_USERS = {
    "company-a": ["manager-a", "employee-a1", "employee-a2"],
    "company-b": ["manager-b", "employee-b1", "employee-b2"],
}


@pytest.fixture
def credit_store(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[MockCreditConnector, list[dict[str, Any]]]:
    for filename in ("companies.json", "employee_credits.json", "price_list.json"):
        shutil.copy(PROJECT_ROOT / "mock_data" / filename, tmp_path / filename)
    (tmp_path / "credit_ledger.jsonl").touch()

    connector = MockCreditConnector(tmp_path)
    audit_events: list[dict[str, Any]] = []

    async def record_audit(**event: Any) -> None:
        audit_events.append(event)

    monkeypatch.setattr(credit_rules, "get_credit_connector", lambda: connector)
    monkeypatch.setattr(credit_rules, "log_event", record_audit)
    return connector, audit_events


def run(operation: Any) -> Any:
    return asyncio.run(operation)


def user(user_id: str, company_id: str, role: Role) -> Identity:
    return Identity(user_id=user_id, company_id=company_id, role=role)


def company_total(connector: MockCreditConnector, company_id: str) -> int:
    company = connector.get_company(company_id)
    assert company is not None
    employee_total = 0
    for user_id in COMPANY_USERS[company_id]:
        employee = connector.get_employee_balance(user_id)
        assert employee is not None
        employee_total += employee["balance"]
    return company["credit_pool"] + employee_total


def test_credit_lifecycle_balances_ledger_and_audit(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, audit_events = credit_store
    owner = user("product-owner", "platform", Role.PRODUCT_OWNER)
    manager = user("manager-a", "company-a", Role.CREDIT_MANAGER)
    employee = user("employee-a1", "company-a", Role.EMPLOYEE)

    starting_total = company_total(connector, "company-a")
    ledger_snapshots: list[list[dict[str, Any]]] = [[]]

    run(credit_rules.give_company_credits(owner, "company-a", 10))
    assert company_total(connector, "company-a") == starting_total + 10
    ledger_snapshots.append(deepcopy(connector.get_ledger_entries()))

    run(credit_rules.assign_credits(manager, "employee-a1", 5))
    assert company_total(connector, "company-a") == starting_total + 10
    ledger_snapshots.append(deepcopy(connector.get_ledger_entries()))

    charge_entry = run(credit_rules.charge(employee, "answer_question", "Simple"))
    assert company_total(connector, "company-a") == starting_total + 9
    ledger_snapshots.append(deepcopy(connector.get_ledger_entries()))

    run(credit_rules.refund(employee, charge_entry["id"]))
    assert company_total(connector, "company-a") == starting_total + 10
    ledger_snapshots.append(deepcopy(connector.get_ledger_entries()))

    for previous, current in zip(ledger_snapshots, ledger_snapshots[1:]):
        assert len(current) == len(previous) + 1
        assert current[: len(previous)] == previous

    assert [entry["type"] for entry in ledger_snapshots[-1]] == [
        "given",
        "assigned",
        "charged",
        "refunded",
    ]
    assert [event["action"] for event in audit_events] == [
        "give_company_credits",
        "assign_credits",
        "charge",
        "refund",
    ]


def test_cannot_assign_more_than_company_pool(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, audit_events = credit_store
    manager = user("manager-a", "company-a", Role.CREDIT_MANAGER)
    company_before = connector.get_company("company-a")
    employee_before = connector.get_employee_balance("employee-a1")

    with pytest.raises(InsufficientCredits):
        run(credit_rules.assign_credits(manager, "employee-a1", 101))

    assert connector.get_company("company-a") == company_before
    assert connector.get_employee_balance("employee-a1") == employee_before
    assert connector.get_ledger_entries() == []
    assert audit_events == []


def test_employee_cannot_assign_credits(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, _ = credit_store
    employee = user("employee-a1", "company-a", Role.EMPLOYEE)

    with pytest.raises(PermissionDenied):
        run(credit_rules.assign_credits(employee, "employee-a2", 1))

    assert connector.get_ledger_entries() == []


def test_credit_manager_cannot_touch_another_company(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, _ = credit_store
    manager = user("manager-a", "company-a", Role.CREDIT_MANAGER)
    company_b_before = connector.get_company("company-b")
    employee_b_before = connector.get_employee_balance("employee-b1")

    with pytest.raises(PermissionDenied):
        run(credit_rules.assign_credits(manager, "employee-b1", 1))

    assert connector.get_company("company-b") == company_b_before
    assert connector.get_employee_balance("employee-b1") == employee_b_before
    assert connector.get_ledger_entries() == []


def test_only_product_owner_can_give_company_credits(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, _ = credit_store
    manager = user("manager-a", "company-a", Role.CREDIT_MANAGER)
    company_before = connector.get_company("company-a")

    with pytest.raises(PermissionDenied):
        run(credit_rules.give_company_credits(manager, "company-a", 10))

    assert connector.get_company("company-a") == company_before
    assert connector.get_ledger_entries() == []


def test_check_balance_uses_configured_prices(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    employee_with_credits = user("employee-a1", "company-a", Role.EMPLOYEE)
    employee_without_credits = user("employee-a2", "company-a", Role.EMPLOYEE)

    assert credit_rules.check_balance(employee_with_credits, "Heavy")
    assert not credit_rules.check_balance(employee_without_credits, "Simple")
    with pytest.raises(PriceNotFound):
        credit_rules.check_balance(employee_with_credits, "Unknown")


def test_charge_fails_without_enough_credits(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, audit_events = credit_store
    employee = user("employee-a2", "company-a", Role.EMPLOYEE)

    with pytest.raises(InsufficientCredits):
        run(credit_rules.charge(employee, "answer_question", "Heavy"))

    assert connector.get_employee_balance("employee-a2")["balance"] == 0
    assert connector.get_ledger_entries() == []
    assert audit_events == []


def test_refund_works_once_only(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, _ = credit_store
    employee = user("employee-a1", "company-a", Role.EMPLOYEE)
    balance_before = connector.get_employee_balance("employee-a1")["balance"]

    charge_entry = run(credit_rules.charge(employee, "answer_question", "Standard"))
    run(credit_rules.refund(employee, charge_entry["id"]))

    assert connector.get_employee_balance("employee-a1")["balance"] == balance_before
    assert len(connector.get_ledger_entries()) == 2

    with pytest.raises(AlreadyRefunded):
        run(credit_rules.refund(employee, charge_entry["id"]))

    assert connector.get_employee_balance("employee-a1")["balance"] == balance_before
    assert len(connector.get_ledger_entries()) == 2


@pytest.mark.parametrize("bad_amount", [0, -1, 1.5, True])
def test_bad_amounts_are_rejected(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
    bad_amount: Any,
) -> None:
    connector, _ = credit_store
    owner = user("product-owner", "platform", Role.PRODUCT_OWNER)

    with pytest.raises(InvalidAmount):
        run(credit_rules.give_company_credits(owner, "company-a", bad_amount))

    assert connector.get_ledger_entries() == []


def test_seed_data_has_two_isolated_companies(
    credit_store: tuple[MockCreditConnector, list[dict[str, Any]]],
) -> None:
    connector, _ = credit_store

    for company_id, users in COMPANY_USERS.items():
        assert connector.get_company(company_id) is not None
        assert len(users) == 3
        assert all(
            connector.get_employee_balance(user_id)["company_id"] == company_id
            for user_id in users
        )
