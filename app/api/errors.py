"""Safe HTTP responses for credit data and rule errors."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.connectors.mock import ConnectorDataError
from app.credits import (
    CreditError,
    CreditNotFound,
    InsufficientCredits,
    InvalidAmount,
    PermissionDenied,
    PriceNotFound,
)
from app.policies import (
    EmbeddingError,
    PolicyError,
    PolicyFileTooLargeError,
    PolicyFileTypeError,
    PolicyInputError,
    PolicyNotFound,
    PolicyPermissionDenied,
)


async def credit_error_response(
    request: Request,
    error: CreditError,
) -> JSONResponse:
    del request
    if isinstance(error, PermissionDenied):
        status_code = 403
    elif isinstance(error, (CreditNotFound, PriceNotFound)):
        status_code = 404
    elif isinstance(error, InsufficientCredits):
        status_code = 409
    elif isinstance(error, InvalidAmount):
        status_code = 422
    else:
        status_code = 422
    return JSONResponse(status_code=status_code, content={"detail": str(error)})


async def connector_error_response(
    request: Request,
    error: ConnectorDataError,
) -> JSONResponse:
    del request, error
    return JSONResponse(
        status_code=503,
        content={"detail": "Credit data is unavailable"},
    )


def register_credit_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(CreditError, credit_error_response)
    app.add_exception_handler(ConnectorDataError, connector_error_response)


async def policy_error_response(
    request: Request,
    error: PolicyError,
) -> JSONResponse:
    del request
    if isinstance(error, PolicyPermissionDenied):
        status_code = 403
    elif isinstance(error, PolicyNotFound):
        status_code = 404
    elif isinstance(error, PolicyFileTooLargeError):
        status_code = 413
    elif isinstance(error, PolicyFileTypeError):
        status_code = 415
    elif isinstance(error, PolicyInputError):
        status_code = 422
    else:
        status_code = 422
    return JSONResponse(status_code=status_code, content={"detail": str(error)})


async def embedding_error_response(
    request: Request,
    error: EmbeddingError,
) -> JSONResponse:
    del request
    return JSONResponse(
        status_code=503,
        content={"detail": str(error)},
    )


def register_policy_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(PolicyError, policy_error_response)
    app.add_exception_handler(EmbeddingError, embedding_error_response)
