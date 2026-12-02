"""Small mock of the HCM identity endpoint."""

from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, status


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
    if identity is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is invalid",
        )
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
