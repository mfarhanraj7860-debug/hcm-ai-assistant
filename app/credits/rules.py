"""Business rules for company and employee credits."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.audit import log_event
from app.auth import Action, Identity, Role, can, same_company
from app.connectors import get_credit_connector
from app.connectors.base import (
    CompanyRecord,
    CreditConnector,
    EmployeeCreditRecord,
    LedgerEntry,
)


class CreditError(RuntimeError):
    """Base error for rejected credit operations."""


class PermissionDenied(CreditError):
    pass


class InvalidAmount(CreditError):
    pass


class CreditNotFound(CreditError):
    pass


class InsufficientCredits(CreditError):
    pass


class AlreadyRefunded(CreditError):
    pass


class PriceNotFound(CreditError):
    pass


async def give_company_credits(
    product_owner: Identity,
    company_id: str,
    amount: int,
    *,
    request_id: UUID | None = None,
) -> LedgerEntry:
    """Add credits to a company pool as the product owner."""

    _validate_amount(amount)
    if not can(product_owner, Action.GIVE_COMPANY_CREDITS):
        raise PermissionDenied("Only the product owner can give company credits")

    connector = get_credit_connector()
    with connector.transaction():
        company = connector.get_company(company_id)
        if company is None:
            raise CreditNotFound(f"Company '{company_id}' was not found")

        balance_after = company["credit_pool"] + amount
        connector.save_company_pool(company_id, balance_after)
        entry = _ledger_entry(
            movement_type="given",
            company_id=company_id,
            user_id=product_owner.user_id,
            amount=amount,
            balance_after=balance_after,
            request_id=request_id,
        )
        connector.append_ledger_entry(entry)

    await _audit_move(product_owner, "give_company_credits", entry)
    return entry


async def assign_credits(
    credit_manager: Identity,
    employee_id: str,
    amount: int,
    *,
    request_id: UUID | None = None,
) -> LedgerEntry:
    """Move company-pool credits to an employee in the same company."""

    _validate_amount(amount)
    if not can(credit_manager, Action.ASSIGN_CREDITS):
        raise PermissionDenied("Only a credit manager can assign credits")

    connector = get_credit_connector()
    with connector.transaction():
        employee = connector.get_employee_balance(employee_id)
        if employee is None or employee["role"] != Role.EMPLOYEE.value:
            raise CreditNotFound(f"Employee '{employee_id}' was not found")
        if not same_company(credit_manager, employee["company_id"]):
            raise PermissionDenied("Credit managers can assign only in their company")

        company = connector.get_company(credit_manager.company_id)
        if company is None:
            raise CreditNotFound(
                f"Company '{credit_manager.company_id}' was not found"
            )
        if company["id"] != employee["company_id"]:
            raise PermissionDenied("Employee does not belong to the manager's company")
        if company["credit_pool"] < amount:
            raise InsufficientCredits("Company pool does not have enough credits")

        pool_after = company["credit_pool"] - amount
        employee_balance_after = employee["balance"] + amount
        connector.save_company_pool(company["id"], pool_after)
        connector.save_employee_balance(employee_id, employee_balance_after)
        entry = _ledger_entry(
            movement_type="assigned",
            company_id=company["id"],
            user_id=employee_id,
            amount=amount,
            balance_after=employee_balance_after,
            request_id=request_id,
        )
        connector.append_ledger_entry(entry)

    await _audit_move(credit_manager, "assign_credits", entry)
    return entry


def check_balance(user: Identity, price_level: str) -> bool:
    """Return whether the verified user can afford a configured price."""

    connector = get_credit_connector()
    price = _price(connector, price_level)
    employee = _own_balance(connector, user)
    return employee["balance"] >= price


async def charge(
    user: Identity,
    action: str,
    price_level: str,
    *,
    request_id: UUID | None = None,
) -> LedgerEntry:
    """Deduct the configured price after an action succeeds."""

    if not action.strip():
        raise CreditError("Action is required")

    connector = get_credit_connector()
    with connector.transaction():
        price = _price(connector, price_level)
        employee = _own_balance(connector, user)
        if employee["balance"] < price:
            raise InsufficientCredits("Employee does not have enough credits")

        balance_after = employee["balance"] - price
        connector.save_employee_balance(user.user_id, balance_after)
        entry = _ledger_entry(
            movement_type="charged",
            company_id=employee["company_id"],
            user_id=user.user_id,
            amount=price,
            balance_after=balance_after,
            request_id=request_id,
        )
        connector.append_ledger_entry(entry)

    await _audit_move(user, "charge", entry, {"credit_action": action})
    return entry


async def refund(
    user: Identity,
    charge_id: str,
    *,
    request_id: UUID | None = None,
) -> LedgerEntry:
    """Refund one charge to the same verified user, at most once."""

    connector = get_credit_connector()
    with connector.transaction():
        entries = connector.get_ledger_entries()
        original = next(
            (
                entry
                for entry in entries
                if entry["id"] == charge_id and entry["type"] == "charged"
            ),
            None,
        )
        if original is None:
            raise CreditNotFound(f"Charge '{charge_id}' was not found")
        if (
            original["user_id"] != user.user_id
            or original["company_id"] != user.company_id
        ):
            raise PermissionDenied("A charge can be refunded only to its owner")
        if any(
            entry["type"] == "refunded" and entry.get("charge_id") == charge_id
            for entry in entries
        ):
            raise AlreadyRefunded("Charge has already been refunded")

        employee = _own_balance(connector, user)
        balance_after = employee["balance"] + original["amount"]
        connector.save_employee_balance(user.user_id, balance_after)
        entry = _ledger_entry(
            movement_type="refunded",
            company_id=user.company_id,
            user_id=user.user_id,
            amount=original["amount"],
            balance_after=balance_after,
            request_id=request_id,
            charge_id=charge_id,
        )
        connector.append_ledger_entry(entry)

    await _audit_move(user, "refund", entry)
    return entry


def get_own_balance(user: Identity) -> dict[str, str | int]:
    """Return only the verified user's credit balance."""

    if not can(user, Action.VIEW_OWN_DATA):
        raise PermissionDenied("You cannot view this credit balance")
    employee = _own_balance(get_credit_connector(), user)
    return {
        "user_id": employee["user_id"],
        "company_id": employee["company_id"],
        "balance": employee["balance"],
    }


def get_company_pools(user: Identity) -> list[CompanyRecord]:
    """Return the caller's pool, or all pools for the product owner."""

    if not can(user, Action.VIEW_CREDIT_POOL):
        raise PermissionDenied("You cannot view company credit pools")

    connector = get_credit_connector()
    if user.role is Role.PRODUCT_OWNER:
        return connector.list_companies()

    company = connector.get_company(user.company_id)
    if company is None:
        raise CreditNotFound(f"Company '{user.company_id}' was not found")
    return [company]


def get_credit_ledger(user: Identity) -> list[LedgerEntry]:
    """Return ledger entries visible to the verified user's role."""

    if not can(user, Action.VIEW_CREDIT_LEDGER):
        raise PermissionDenied("You cannot view credit ledger entries")

    entries = get_credit_connector().get_ledger_entries()
    if user.role is Role.PRODUCT_OWNER:
        return entries
    if user.role is Role.CREDIT_MANAGER:
        return [entry for entry in entries if entry["company_id"] == user.company_id]
    if user.role is Role.EMPLOYEE:
        return [entry for entry in entries if entry["user_id"] == user.user_id]
    return []


def get_companies(user: Identity) -> list[CompanyRecord]:
    """Return all companies to the product owner."""

    if not can(user, Action.VIEW_COMPANIES):
        raise PermissionDenied("You cannot view companies")
    return get_credit_connector().list_companies()


def get_prices(user: Identity) -> dict[str, int]:
    """Return the configured price list to a verified user."""

    if not can(user, Action.VIEW_CREDIT_PRICES):
        raise PermissionDenied("You cannot view credit prices")
    return get_credit_connector().get_price_list()


def _validate_amount(amount: int) -> None:
    if type(amount) is not int or amount <= 0:
        raise InvalidAmount("Credit amount must be a whole number above zero")


def _price(connector: CreditConnector, price_level: str) -> int:
    price = connector.get_price_list().get(price_level)
    if price is None:
        raise PriceNotFound(f"Price level '{price_level}' was not found")
    if type(price) is not int or price <= 0:
        raise CreditError(f"Price level '{price_level}' is invalid")
    return price


def _own_balance(
    connector: CreditConnector,
    user: Identity,
) -> EmployeeCreditRecord:
    employee = connector.get_employee_balance(user.user_id)
    if employee is None or employee["company_id"] != user.company_id:
        raise CreditNotFound("Credit balance was not found for this user")
    return employee


def _ledger_entry(
    *,
    movement_type: str,
    company_id: str,
    user_id: str,
    amount: int,
    balance_after: int,
    request_id: UUID | None,
    charge_id: str | None = None,
) -> LedgerEntry:
    entry: LedgerEntry = {
        "id": str(uuid4()),
        "time": datetime.now(timezone.utc).isoformat(),
        "type": movement_type,
        "company_id": company_id,
        "user_id": user_id,
        "amount": amount,
        "balance_after": balance_after,
        "request_id": str(request_id or uuid4()),
    }
    if charge_id is not None:
        entry["charge_id"] = charge_id
    return entry


async def _audit_move(
    actor: Identity,
    action: str,
    entry: LedgerEntry,
    extra_details: dict[str, str] | None = None,
) -> None:
    details: dict[str, str | int] = {
        "ledger_id": entry["id"],
        "movement_type": entry["type"],
        "amount": entry["amount"],
        "balance_after": entry["balance_after"],
    }
    details.update(extra_details or {})
    await log_event(
        request_id=UUID(entry["request_id"]),
        user_id=actor.user_id,
        company_id=actor.company_id,
        role=actor.role.value,
        event_type="credit_move",
        action=action,
        result="success",
        details=details,
    )
