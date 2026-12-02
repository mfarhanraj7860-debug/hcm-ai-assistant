"""Middleware that records every request to the agent application."""

from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from app.audit.logger import log_event
from app.auth.service import Identity


async def audit_request(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Run a request and persist its audit event before returning."""

    request_id = uuid4()
    request.state.request_id = request_id

    try:
        response = await call_next(request)
    except Exception:
        try:
            await _write_request_event(request, request_id, 500)
        except Exception:
            return _audit_failure_response(request_id)
        raise

    try:
        await _write_request_event(request, request_id, response.status_code)
    except Exception:
        return _audit_failure_response(request_id)

    response.headers["X-Request-ID"] = str(request_id)
    return response


async def _write_request_event(
    request: Request,
    request_id: UUID,
    status_code: int,
) -> None:
    identity = getattr(request.state, "identity", None)
    if not isinstance(identity, Identity):
        identity = None

    route = request.scope.get("route")
    action = getattr(route, "path", "unmatched_route")

    if status_code == 401:
        event_type = "failed_login"
        result = "denied"
    elif status_code == 403:
        event_type = "permission_denied"
        result = "denied"
    elif status_code >= 400:
        event_type = "http_request"
        result = "error"
    else:
        event_type = "http_request"
        result = "success"

    await log_event(
        request_id=request_id,
        user_id=identity.user_id if identity else "",
        company_id=identity.company_id if identity else "",
        role=identity.role.value if identity else "",
        event_type=event_type,
        action=action,
        result=result,
        details={
            "method": request.method,
            "status_code": status_code,
        },
    )


def _audit_failure_response(request_id: UUID) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "Request could not be audited"},
        headers={"X-Request-ID": str(request_id)},
    )
