"""Centralized configuration using Pydantic Settings.

Loads from YAML files (config/dev/*.yaml) and environment variables.
Sensitive values come from env vars only, never committed to config files.
"""

import os
from pathlib import Path
from typing import Optional
from functools import lru_cache

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class KafkaSettings(BaseSettings):
    """Kafka connection and consumer/producer settings."""
    model_config = SettingsConfigDict(env_prefix="KAFKA_")

    brokers: str = "localhost:9092"
    security_protocol: str = "PLAINTEXT"
    sasl_mechanism: str = ""
    sasl_username: str = ""
    sasl_password: str = ""

    # Consumer
    consumer_group: str = "backend-analytics-group"
    consumer_auto_offset_reset: str = "latest"
    consumer_enable_auto_commit: bool = True
    consumer_max_poll_records: int = 500
    consumer_session_timeout_ms: int = 30000

    # Producer
    producer_acks: str = "all"
    producer_compression: str = "snappy"
    producer_linger_ms: int = 10
    producer_batch_size: int = 16384


class RedisSettings(BaseSettings):
    """Redis connection settings."""
    model_config = SettingsConfigDict(env_prefix="REDIS_")

    host: str = "localhost"
    port: int = 6379
    password: str = ""
    db: int = 0
    max_connections: int = 50
    socket_timeout: float = 2.0
    socket_connect_timeout: float = 2.0


class HiveSettings(BaseSettings):
    """Hive connection settings."""
    model_config = SettingsConfigDict(env_prefix="HIVE_")

    host: str = "hadoop03"
    port: int = 10000
    username: str = "hive"
    database: str = "live_ads"
    auth: str = "NOSASL"
    kerberos_service_name: str = ""


class HBaseSettings(BaseSettings):
    """HBase Thrift connection settings."""
    model_config = SettingsConfigDict(env_prefix="HBASE_")

    host: str = "hadoop02"
    port: int = 9090
    table_prefix: str = "live_stream"


class PostgresSettings(BaseSettings):
    """Metadata database (PostgreSQL / MySQL)."""
    model_config = SettingsConfigDict(env_prefix="DB_")

    url: str = "sqlite+aiosqlite:///d:/livedata/data/metadata.db"
    echo: bool = False
    pool_size: int = 10
    max_overflow: int = 20


class SecuritySettings(BaseSettings):
    """JWT and password hashing settings."""
    model_config = SettingsConfigDict(env_prefix="SECURITY_")

    secret_key: str = "change-me-in-production-use-env-var"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    bcrypt_rounds: int = 12


class CORSSettings(BaseSettings):
    """CORS configuration."""
    model_config = SettingsConfigDict(env_prefix="CORS_")

    allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8080",
    ]
    allowed_methods: list[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    allowed_headers: list[str] = ["*"]
    allow_credentials: bool = True


class AppSettings(BaseSettings):
    """Application-level settings."""
    model_config = SettingsConfigDict(env_prefix="APP_")

    name: str = "LiveStream Analytics"
    version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"
    log_level: str = "INFO"
    log_format: str = "json"

    # API
    api_v1_prefix: str = "/api/v1"

    # WebSocket
    ws_heartbeat_interval: int = 30
    ws_push_interval: float = 2.0
    ws_max_connections: int = 1000

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 60

    # Data retention
    metrics_retention_hours: int = 72
    alert_retention_days: int = 30


class Settings(BaseSettings):
    """Root settings aggregating all sub-settings."""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app: AppSettings = Field(default_factory=AppSettings)
    kafka: KafkaSettings = Field(default_factory=KafkaSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    hive: HiveSettings = Field(default_factory=HiveSettings)
    hbase: HBaseSettings = Field(default_factory=HBaseSettings)
    db: PostgresSettings = Field(default_factory=PostgresSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    cors: CORSSettings = Field(default_factory=CORSSettings)


def load_settings(config_dir: Optional[str] = None) -> Settings:
    """Load settings from YAML config files, overlaid with env vars.

    Order of precedence (last wins):
    1. Default values in Settings classes
    2. config/dev/*.yaml files
    3. Environment variables
    """
    settings = Settings()

    if config_dir:
        config_path = Path(config_dir)
        if config_path.is_dir():
            _load_yaml_overrides(settings, config_path)

    return settings


def _load_yaml_overrides(settings: Settings, config_path: Path) -> None:
    """Apply YAML config file values as overrides."""
    yaml_files = sorted(config_path.glob("*.yaml"))
    for yf in yaml_files:
        try:
            with open(yf) as f:
                data = yaml.safe_load(f)
            if not data:
                continue
            # Update sub-settings based on filename
            section_name = yf.stem  # e.g., "kafka", "redis", "app"
            if hasattr(settings, section_name):
                section = getattr(settings, section_name)
                if isinstance(data, dict):
                    for k, v in data.items():
                        if hasattr(section, k):
                            setattr(section, k, v)
        except Exception as e:
            import logging
            logging.getLogger("config").warning(f"Failed to load config {yf}: {e}")


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    config_dir = os.environ.get("CONFIG_DIR", "")
    return load_settings(config_dir if config_dir else None)
