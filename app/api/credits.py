"""HTTP routes for viewing and distributing credits."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.auth import Action, Identity, require
from app.credits import (
    assign_credits,
    get_companies,
    get_company_pools,
    get_credit_ledger,
    get_own_balance,
    get_prices,
    give_company_credits,
)


router = APIRouter()

PositiveWholeNumber = Annotated[int, Field(strict=True, gt=0)]
NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, strict=True),
]


class GiveCreditsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: PositiveWholeNumber


class AssignCreditsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_id: NonEmptyText
    amount: PositiveWholeNumber


@router.post("/admin/companies/{company_id}/credits")
async def give_credits_route(
    request: Request,
    company_id: Annotated[str, Path(min_length=1, pattern=r".*\S.*")],
    body: GiveCreditsRequest,
    user: Annotated[Identity, Depends(require(Action.GIVE_COMPANY_CREDITS))],
    idempotency_key: Annotated[UUID | None, Header(alias="Idempotency-Key")] = None,
) -> dict:
    return await give_company_credits(
        user,
        company_id.strip(),
        body.amount,
        request_id=idempotency_key or request.state.request_id,
    )


@router.post("/credits/assign")
async def assign_credits_route(
    request: Request,
    body: AssignCreditsRequest,
    user: Annotated[Identity, Depends(require(Action.ASSIGN_CREDITS))],
    idempotency_key: Annotated[UUID | None, Header(alias="Idempotency-Key")] = None,
) -> dict:
    return await assign_credits(
        user,
        body.employee_id,
        body.amount,
        request_id=idempotency_key or request.state.request_id,
    )


@router.get("/credits/me")
async def own_balance_route(
    user: Annotated[Identity, Depends(require(Action.VIEW_OWN_DATA))],
) -> dict:
    return get_own_balance(user)


@router.get("/credits/pool")
async def company_pool_route(
    user: Annotated[Identity, Depends(require(Action.VIEW_CREDIT_POOL))],
) -> list[dict]:
    return get_company_pools(user)


@router.get("/credits/ledger")
async def credit_ledger_route(
    user: Annotated[Identity, Depends(require(Action.VIEW_CREDIT_LEDGER))],
) -> list[dict]:
    return get_credit_ledger(user)


@router.get("/admin/companies")
async def companies_route(
    user: Annotated[Identity, Depends(require(Action.VIEW_COMPANIES))],
) -> list[dict]:
    return get_companies(user)


@router.get("/credits/prices")
async def prices_route(
    user: Annotated[Identity, Depends(require(Action.VIEW_CREDIT_PRICES))],
) -> dict[str, int]:
    return get_prices(user)
