"""Small mock of the HCM identity endpoint."""

from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, status

from app.connectors.mock import MockCreditConnector


app = FastAPI(title="Mock HCM Backend")

IDENTITIES = {
    "employee": {
        "user_id": "employee-a1",
        "company_id": "company-a",
        "role": "employee",
    },
    "credit-manager": {
        "user_id": "manager-a",
        "company_id": "company-a",
        "role": "credit_manager",
    },
    "product-owner": {
        "user_id": "product-owner",
        "company_id": "platform",
        "role": "product_owner",
    },
}


@app.get("/me")
async def me(authorization: Annotated[str | None, Header()] = None) -> dict[str, str]:
    """Return the identity associated with a fake bearer token."""

    token = _read_bearer_token(authorization)
    if token == "expired":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired",
        )

    identity = IDENTITIES.get(token)
    if identity is None and token.startswith("credit-manager:"):
        company_id = token.removeprefix("credit-manager:")
        connector = MockCreditConnector()
        if company_id and connector.get_company(company_id) is not None:
            managers = connector.list_company_employees(company_id)
            manager = next((person for person in managers if person["role"] == "credit_manager"), None)
            identity = {
                "user_id": manager["id"] if manager else f"dev-manager-{company_id}",
                "company_id": company_id,
                "role": "credit_manager",
            }
    if identity is None and token.startswith("employee:"):
        user_id = token.removeprefix("employee:")
        employee = MockCreditConnector().get_employee_balance(user_id) if user_id else None
        if employee is not None and employee["role"] == "employee":
            identity = {
                "user_id": employee["user_id"],
                "company_id": employee["company_id"],
                "role": "employee",
            }
    if identity is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is invalid",
        )
    identity = dict(identity)
    employee = MockCreditConnector().get_employee_balance(identity["user_id"])
    if (
        employee is not None
        and employee["company_id"] == identity["company_id"]
        and employee["role"] == identity["role"]
    ):
        identity["display_name"] = employee["name"]
    return identity


def _read_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization bearer token is required",
        )

    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must use a bearer token",
        )
    return token.strip()
