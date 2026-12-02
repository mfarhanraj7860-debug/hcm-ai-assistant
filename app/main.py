"""FastAPI application entry point."""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    chat_router,
    company_router,
    credit_router,
    policy_router,
    register_credit_error_handlers,
    register_policy_error_handlers,
)
from app.audit.middleware import audit_request
from app.auth import Action, Identity, require
from app.config import get_settings


app = FastAPI(title="HCM AI Assistant")
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(settings.dashboard_origin).rstrip("/")],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.middleware("http")(audit_request)
app.include_router(company_router)
app.include_router(credit_router)
app.include_router(policy_router)
app.include_router(chat_router)
register_credit_error_handlers(app)
register_policy_error_handlers(app)


@app.get("/health")
async def health() -> dict[str, str]:
    """Report whether the API process is running."""

    return {"status": "ok"}


@app.get("/test/credit-manager")
async def credit_manager_test(
    user: Annotated[Identity, Depends(require(Action.ASSIGN_CREDITS))],
) -> dict[str, str | bool]:
    """Proof route restricted to credit managers."""

    return {"allowed": True, "user_id": user.user_id}


@app.get("/test/product-owner")
async def product_owner_test(
    user: Annotated[Identity, Depends(require(Action.REGISTER_COMPANY))],
) -> dict[str, str | bool]:
    """Proof route restricted to product owners."""

    return {"allowed": True, "user_id": user.user_id}
