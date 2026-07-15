"""Flink job configuration loaded from YAML and environment variables."""

import os
import json
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class FlinkJobConfig:
    """Configuration for all Flink streaming jobs."""

    # Kafka
    kafka_brokers: str = "hadoop01:9092,hadoop02:9093,hadoop03:9094"
    kafka_consumer_group: str = "flink-livestream-analytics"
    kafka_raw_events_topic: str = "live_raw_events"
    kafka_viewer_metrics_topic: str = "live_viewer_metrics"
    kafka_sales_metrics_topic: str = "live_sales_metrics"
    kafka_sentiment_metrics_topic: str = "live_sentiment_metrics"
    kafka_hot_products_topic: str = "live_hot_products"
    kafka_anomaly_alerts_topic: str = "live_anomaly_alerts"

    # Redis
    redis_host: str = "hadoop01"
    redis_port: int = 6379
    redis_password: str = ""
    redis_db: int = 0

    # HBase
    hbase_thrift_host: str = "hadoop02"
    hbase_thrift_port: int = 9090

    # Checkpoint
    checkpoint_interval_ms: int = 60000
    checkpoint_dir: str = "hdfs://hadoop01:8020/flink/checkpoints"
    state_backend: str = "rocksdb"

    # Window defaults
    default_tumbling_window_seconds: int = 10
    default_sliding_window_seconds: int = 300
    default_sliding_slide_seconds: int = 30
    default_session_gap_seconds: int = 1800
    allowed_lateness_seconds: int = 60

    # Job-specific
    viewer_metrics_window_seconds: int = 10
    sales_metrics_window_seconds: int = 10
    sentiment_window_seconds: int = 300
    sentiment_slide_seconds: int = 30
    hot_products_window_seconds: int = 60
    anomaly_window_size: int = 60  # 1-minute windows for rolling baseline

    # Parallelism
    default_parallelism: int = 4
    max_parallelism: int = 16

    @classmethod
    def from_file(cls, path: str) -> "FlinkJobConfig":
        with open(path) as f:
            data = json.load(f)
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    @classmethod
    def from_env(cls) -> "FlinkJobConfig":
        config = cls()
        for field_name, field_def in cls.__dataclass_fields__.items():
            env_key = f"FLINK_{field_name.upper()}"
            if env_key in os.environ:
                raw = os.environ[env_key]
                field_type = type(getattr(config, field_name))
                if field_type == bool:
                    setattr(config, field_name, raw.lower() in ("1", "true", "yes"))
                elif field_type == int:
                    setattr(config, field_name, int(raw))
                elif field_type == float:
                    setattr(config, field_name, float(raw))
                else:
                    setattr(config, field_name, raw)
        return config
