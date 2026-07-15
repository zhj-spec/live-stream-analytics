"""FastAPI application factory for Live-Streaming E-Commerce Analytics Backend.

Wires together all routers, middleware, and service dependencies.
Run with: uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from backend.config import get_settings
from backend.core.exception_handlers import register_exception_handlers
from backend.core.logging_config import configure_logging
from backend.middleware.cors import setup_cors
from backend.middleware.logging_middleware import LoggingMiddleware
from backend.middleware.rate_limit import RateLimitMiddleware
from backend.dependencies import startup_services, shutdown_services


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup and shutdown services."""
    settings = get_settings()

    # Configure logging
    configure_logging(settings.app.log_level, settings.app.log_format == "json")

    import structlog
    logger = structlog.get_logger("backend")
    logger.info(
        f"Starting {settings.app.name} v{settings.app.version}",
        environment=settings.app.environment,
    )

    # Startup all services
    await startup_services()

    logger.info("Application startup complete")
    yield

    # Shutdown
    logger.info("Application shutting down...")
    await shutdown_services()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        Configured FastAPI application instance.
    """
    settings = get_settings()

    app = FastAPI(
        title=settings.app.name,
        version=settings.app.version,
        description="Big Data Live-Streaming E-Commerce Analytics System",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # ---- Middleware (order matters: last added = first executed) ----
    setup_cors(app)
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(RateLimitMiddleware)

    # ---- Exception handlers ----
    register_exception_handlers(app)

    # ---- API Routers ----
    from backend.api.v1 import auth, dashboard, analytics, admin, monitoring, rooms, analytics_data
    from backend.api.ws import realtime

    api_prefix = settings.app.api_v1_prefix
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(dashboard.router, prefix=api_prefix)
    app.include_router(analytics.router, prefix=api_prefix)
    app.include_router(admin.router, prefix=api_prefix)
    app.include_router(monitoring.router, prefix=api_prefix)
    app.include_router(rooms.router, prefix=api_prefix)
    app.include_router(analytics_data.router, prefix=api_prefix)

    # WebSocket routes (no prefix)
    app.include_router(realtime.router)

    # ---- Root redirect ----
    @app.get("/")
    async def root():
        return {
            "name": settings.app.name,
            "version": settings.app.version,
            "docs": "/api/docs",
            "health": "/api/v1/monitoring/health",
        }

    return app


# Create the application instance
app = create_app()

if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.app.debug,
        log_level=settings.app.log_level.lower(),
    )
