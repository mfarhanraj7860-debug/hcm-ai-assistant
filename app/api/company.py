"""Identity and company administration routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.auth import Action, Identity, get_current_user, require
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
