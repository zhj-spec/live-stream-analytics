"""CORS middleware configuration."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings


def setup_cors(app: FastAPI) -> None:
    """Configure CORS for the FastAPI application."""
    settings = get_settings().cors

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=settings.allowed_methods,
        allow_headers=settings.allowed_headers,
        allow_credentials=settings.allow_credentials,
        expose_headers=["X-Request-ID", "X-Correlation-ID"],
    )
