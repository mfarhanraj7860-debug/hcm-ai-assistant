"""Identity and company administration routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.auth import Action, Identity, get_current_user, require
from app.config import get_settings
from app.connectors import get_credit_connector


router = APIRouter()
CompanyName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
        strict=True,
    ),
]


class RegisterCompanyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: CompanyName


class RegisterEmployeeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: CompanyName


@router.get("/dev/companies")
async def development_companies_route(
    user: Annotated[Identity, Depends(require(Action.ASSIGN_CREDITS))],
) -> list[dict[str, str]]:
    """Offer registered companies to mock credit managers during development."""

    del user
    if get_settings().data_mode != "mock":
        raise HTTPException(status_code=404)
    return [
        {"id": company["id"], "name": company["name"]}
        for company in get_credit_connector().list_companies()
    ]


@router.get("/dev/employees")
async def development_employees_route(
    user: Annotated[Identity, Depends(require(Action.ASSIGN_CREDITS))],
) -> list[dict[str, str]]:
    """Offer mock employees to the development login form."""

    del user
    if get_settings().data_mode != "mock":
        raise HTTPException(status_code=404)
    connector = get_credit_connector()
    return [
        {"id": employee["id"], "name": employee["name"], "company_id": company["id"]}
        for company in connector.list_companies()
        for employee in connector.list_company_employees(company["id"])
        if employee["role"] == "employee"
    ]


@router.get("/me")
async def current_user_route(
    user: Annotated[Identity, Depends(get_current_user)],
) -> dict[str, str]:
    """Return only the identity verified by the backend."""

    return {
        "user_id": user.user_id,
        "company_id": user.company_id,
        "role": user.role.value,
    }


@router.post("/admin/companies")
async def register_company_route(
    body: RegisterCompanyRequest,
    user: Annotated[Identity, Depends(require(Action.REGISTER_COMPANY))],
) -> dict[str, str | int]:
    """Register a company through the configured connector."""

    del user
    return get_credit_connector().register_company(body.name)


@router.get("/company/employees")
async def company_employees_route(
    user: Annotated[
        Identity,
        Depends(require(Action.VIEW_COMPANY_EMPLOYEES)),
    ],
) -> list[dict[str, str | int]]:
    """List people from the verified user's own company."""

    return get_credit_connector().list_company_employees(user.company_id)


@router.post("/company/employees")
async def register_employee_route(
    body: RegisterEmployeeRequest,
    user: Annotated[Identity, Depends(require(Action.REGISTER_EMPLOYEE))],
) -> dict[str, str | int]:
    """Add an employee with no credits to the manager's verified company."""

    connector = get_credit_connector()
    if connector.get_company(user.company_id) is None:
        raise HTTPException(status_code=404, detail="Company was not found")
    return connector.register_employee(user.company_id, body.name)
