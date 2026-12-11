"""
Central error types and handlers.

Every error response has the same shape:
    {"detail": "<safe human-readable message>", "code": "<machine code>", "request_id": "<id>"}

`detail` is kept for backward compatibility with FastAPI's default format, which the
frontend already reads. Internal exception text is logged, never returned.
"""

import logging
import uuid

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("argus.errors")


class AppError(Exception):
    """An expected, user-facing error raised by services."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST, code: str = "bad_request"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found."):
        super().__init__(message, status.HTTP_404_NOT_FOUND, "not_found")


class UpstreamError(AppError):
    """An external data provider failed or returned unusable data."""

    def __init__(self, message: str, status_code: int = status.HTTP_502_BAD_GATEWAY, code: str = "upstream_error"):
        super().__init__(message, status_code, code)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or uuid.uuid4().hex[:12]


def _body(request: Request, detail, code: str) -> dict:
    return {"detail": detail, "code": code, "request_id": _request_id(request)}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(request, exc.message, exc.code))

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException):
        code = {401: "unauthorized", 403: "forbidden", 404: "not_found", 409: "conflict",
                429: "rate_limited", 503: "unavailable"}.get(exc.status_code, "http_error")
        return JSONResponse(status_code=exc.status_code, content=_body(request, exc.detail, code),
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        # Keep FastAPI's structured list so the frontend can show field errors,
        # but drop the echoed raw input values.
        errors = [{k: v for k, v in e.items() if k in ("type", "loc", "msg")} for e in exc.errors()]
        return JSONResponse(status_code=422,
                            content=_body(request, errors, "validation_error"))

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
        logger.error("Database error [%s] %s %s: %s", _request_id(request), request.method,
                     request.url.path, type(exc).__name__)
        # Connection-level failures (pooler down, network, auth to Postgres) are
        # reported as 503 so the UI can say "database unavailable" rather than
        # a generic server error or "backend unreachable".
        if isinstance(exc, OperationalError) or (isinstance(exc, DBAPIError) and exc.connection_invalidated):
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=_body(request, "The database is currently unavailable. Please try again shortly.",
                              "database_unavailable"),
                headers={"Retry-After": "15"},
            )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_body(request, "A database error occurred. It has been logged.", "database_error"),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error [%s] %s %s", _request_id(request), request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_body(request, "An unexpected error occurred. It has been logged.", "internal_error"),
        )
