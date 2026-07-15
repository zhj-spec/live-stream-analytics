"""Public monitoring/health endpoints (no auth required)."""

from fastapi import APIRouter, Depends

from backend.dependencies import get_monitoring_service
from backend.services.monitoring_service import MonitoringService

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/health")
async def health_check(
    monitoring: MonitoringService = Depends(get_monitoring_service),
):
    """Health check endpoint for load balancers."""
    health = await monitoring.get_health_status()
    return {
        "status": health["status"],
        "version": health["version"],
        "uptime_seconds": health["uptime_seconds"],
    }


@router.get("/ready")
async def readiness_check(
    monitoring: MonitoringService = Depends(get_monitoring_service),
):
    """Kubernetes readiness probe."""
    health = await monitoring.get_health_status()
    if health["status"] == "unhealthy":
        return {"status": "not ready", "detail": "One or more dependencies unhealthy"}
    return {"status": "ready"}


@router.get("/metrics")
async def prometheus_metrics():
    """Prometheus scrape endpoint (uses prometheus_client).

    Returns text/plain Prometheus exposition format.
    """
    try:
        from prometheus_client import generate_latest, REGISTRY, CONTENT_TYPE_LATEST
        from fastapi.responses import Response
        return Response(
            content=generate_latest(REGISTRY),
            media_type=CONTENT_TYPE_LATEST,
        )
    except ImportError:
        return {"message": "prometheus_client not installed"}
