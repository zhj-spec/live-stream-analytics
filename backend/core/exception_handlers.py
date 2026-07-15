"""FastAPI exception handlers that convert exceptions to RFC 7807 responses."""

import logging
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.core.exceptions import AppException

logger = logging.getLogger("backend.exceptions")


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """Handle application-specific exceptions."""
    problem = exc.to_problem_detail()
    problem["instance"] = str(request.url)

    if exc.status_code >= 500:
        logger.error(
            f"Internal error: {exc.error_code}",
            extra={
                "error_code": exc.error_code,
                "detail": exc.detail,
                "path": str(request.url.path),
                "method": request.method,
            },
            exc_info=True,
        )
    else:
        logger.warning(
            f"Client error: {exc.error_code} - {exc.detail}",
            extra={
                "error_code": exc.error_code,
                "path": str(request.url.path),
            },
        )

    return JSONResponse(
        status_code=exc.status_code,
        content=problem,
        headers=exc.headers,
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Handle Starlette/FastAPI HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "type": f"about:blank",
            "title": "HTTP Error",
            "status": exc.status_code,
            "detail": exc.detail,
            "instance": str(request.url),
        },
        headers=getattr(exc, "headers", None) or {},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for unexpected exceptions."""
    logger.error(
        f"Unhandled exception: {exc}",
        extra={
            "path": str(request.url.path),
            "method": request.method,
        },
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "type": "about:blank",
            "title": "Internal Server Error",
            "status": 500,
            "detail": "An unexpected error occurred. Please try again later.",
            "instance": str(request.url),
        },
    )


def register_exception_handlers(app) -> None:
    """Register all exception handlers on a FastAPI application."""
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
