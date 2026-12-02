"""FastAPI dependencies for authentication and permission checks."""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from app.auth.permissions import Action, can
from app.auth.service import Identity, get_identity


async def get_current_user(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Identity:
    """Resolve the current user only from a verified bearer token."""

    identity = await get_identity(_bearer_token(authorization))
    request.state.identity = identity
    return identity


def require(action: Action | str) -> Callable[..., Awaitable[Identity]]:
    """Build a route dependency that requires one permission."""

    async def check_permission(
        user: Annotated[Identity, Depends(get_current_user)],
    ) -> Identity:
        if not can(user, action):
            action_name = action.value if isinstance(action, Action) else action
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You do not have permission to perform '{action_name}'",
            )
        return user

    return check_permission


def _bearer_token(authorization: str | None) -> str | None:
    if authorization is None:
        return None

    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must use a bearer token",
        )
    return token.strip()
