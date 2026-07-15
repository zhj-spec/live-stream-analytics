"""FastAPI dependency injection setup.

Provides all services and clients as FastAPI dependencies,
ensuring proper lifecycle management (init/shutdown).
"""

from typing import AsyncGenerator

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from backend.config import get_settings, PostgresSettings
from backend.services.redis_client import RedisClient
from backend.services.hive_client import HiveClient
from backend.services.dashboard_service import DashboardService
from backend.services.monitoring_service import MonitoringService
from backend.services.user_service import UserService
from backend.services.kafka_consumer import MetricsKafkaConsumer


# ---- Database ----
_async_engine = None
_async_session_factory = None


def get_engine():
    global _async_engine, _async_session_factory
    if _async_engine is None:
        settings = get_settings().db
        engine_kwargs = dict(echo=settings.echo)
        # SQLite doesn't support pool_size/max_overflow
        if "sqlite" not in settings.url:
            engine_kwargs["pool_size"] = settings.pool_size
            engine_kwargs["max_overflow"] = settings.max_overflow
        _async_engine = create_async_engine(settings.url, **engine_kwargs)
        _async_session_factory = async_sessionmaker(
            _async_engine, class_=AsyncSession, expire_on_commit=False,
        )
    return _async_engine


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yield a database session."""
    engine = get_engine()
    async with _async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ---- Service Singletons ----
_redis_client: RedisClient | None = None
_hive_client: HiveClient | None = None
_kafka_consumer: MetricsKafkaConsumer | None = None
_dashboard_service: DashboardService | None = None
_monitoring_service: MonitoringService | None = None


_redis_available = False
_hive_available = False
_kafka_available = False
_connect_attempted = False


async def get_redis() -> RedisClient | None:
    """Get or create Redis client singleton. Returns None if unavailable."""
    global _redis_client, _redis_available, _connect_attempted
    if _redis_client is None and not _connect_attempted:
        _connect_attempted = True
        try:
            _redis_client = RedisClient()
            await _redis_client.connect()
            _redis_available = True
        except Exception:
            import logging
            logging.getLogger("backend.deps").warning("Redis unavailable - running in degraded mode")
    return _redis_client if _redis_available else None


async def get_hive() -> HiveClient | None:
    """Get Hive client. Returns None if unavailable."""
    global _hive_client, _hive_available
    if _hive_client is None:
        _hive_client = HiveClient()
        try:
            ok = await _hive_client.connect()
            _hive_available = ok
        except Exception:
            pass
    return _hive_client if _hive_available else None


async def get_kafka_consumer() -> MetricsKafkaConsumer | None:
    """Get Kafka consumer. Returns None if unavailable."""
    global _kafka_consumer
    if _kafka_consumer is None:
        redis = await get_redis()
        _kafka_consumer = MetricsKafkaConsumer(redis)
        await _kafka_consumer.start()
    return _kafka_consumer


async def get_dashboard_service() -> DashboardService | None:
    """Get dashboard service. Returns None if Redis unavailable."""
    global _dashboard_service
    if _dashboard_service is None:
        redis = await get_redis()
        if redis is None:
            return None
        hive = await get_hive()
        _dashboard_service = DashboardService(redis, hive or HiveClient())
    return _dashboard_service


async def get_monitoring_service() -> MonitoringService:
    """Get monitoring service. Works without Redis for health checks."""
    global _monitoring_service
    if _monitoring_service is None:
        redis = await get_redis()
        _monitoring_service = MonitoringService(redis)
    return _monitoring_service


async def get_user_service(
    session: AsyncSession = Depends(get_db_session),
) -> UserService:
    """Get user service (per-request, depends on DB session)."""
    return UserService(session)


# ---- Application Lifecycle ----

async def startup_services() -> None:
    """Initialize all services on application startup (non-blocking)."""
    from backend.core.logging_config import configure_logging
    settings = get_settings()
    configure_logging(settings.app.log_level, settings.app.log_format == "json")

    import logging, asyncio
    logger = logging.getLogger("backend.lifecycle")
    logger.info("Starting services (background)...")

    # Initialize database first (critical)
    try:
        engine = get_engine()
        from backend.models.base import Base
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created/verified")
    except Exception as e:
        logger.warning(f"Database initialization issue: {e}")

    # Connect external services in background (non-blocking)
    async def connect_redis():
        try:
            await get_redis()
            logger.info("Redis connected")
        except Exception as e:
            logger.warning(f"Redis unavailable: {e}")

    async def connect_hive():
        try:
            await get_hive()
            logger.info("Hive connected")
        except Exception as e:
            logger.warning(f"Hive unavailable: {e}")

    asyncio.create_task(connect_redis())
    asyncio.create_task(connect_hive())

    # Start Douyin WebSocket for real-time comments
    try:
        from crawl_framework.ws_realtime_service import start_ws_service
        start_ws_service("646454278948")
        logger.info("Douyin WebSocket service started")
    except Exception as e:
        logger.warning(f"WebSocket service unavailable: {e}")

    # Start Kafka dashboard reader
    try:
        from backend.services.kafka_reader import KafkaDashboardReader
        reader = KafkaDashboardReader("192.168.16.111:9092,192.168.16.20:9092,192.168.16.3:9092")
        reader.start_background()
        logger.info("Kafka dashboard reader started")
    except Exception as e:
        logger.warning(f"Kafka reader unavailable: {e}")

    logger.info("Application startup complete")


async def shutdown_services() -> None:
    """Shutdown all services on application stop."""
    import logging
    logger = logging.getLogger("backend.lifecycle")
    logger.info("Shutting down services...")

    if _kafka_consumer:
        await _kafka_consumer.stop()

    if _redis_client:
        await _redis_client.disconnect()

    if _hive_client:
        await _hive_client.disconnect()

    if _async_engine:
        await _async_engine.dispose()

    logger.info("All services shut down")
