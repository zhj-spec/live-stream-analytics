"""Simulator configuration management with sensible defaults."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import json
import os


@dataclass
class SimulatorConfig:
    """Configuration for the live-streaming data simulator."""

    # Number of entities
    num_rooms: int = 50
    num_users: int = 5000
    num_products: int = 200

    # Rate control
    events_per_second: int = 100
    run_duration_seconds: int = 0  # 0 = run indefinitely
    warmup_seconds: int = 10       # Ramp-up period

    # Room settings
    rooms_active_ratio: float = 0.6  # Portion of rooms live at any time
    room_duration_min: int = 30      # Minimum room session in minutes
    room_duration_max: int = 240     # Maximum room session in minutes
    room_idle_period_min: int = 10   # Minimum time between sessions (minutes)
    room_idle_period_max: int = 120  # Maximum time between sessions

    # Viewer behavior
    viewer_base_count: tuple[int, int] = (500, 50000)  # (min, max) per room
    viewer_surge_probability: float = 0.05              # Per-minute surge probability
    viewer_surge_multiplier: tuple[float, float] = (1.5, 5.0)
    viewer_enter_rate: tuple[float, float] = (0.01, 0.15)  # Per-second per-room
    viewer_leave_rate: tuple[float, float] = (0.005, 0.10)
    avg_watch_seconds: tuple[float, float] = (60.0, 1200.0)  # (min, max)

    # Comment behavior
    comments_per_minute_range: tuple[float, float] = (1.0, 30.0)
    comment_product_mention_prob: float = 0.15

    # Order behavior
    order_rate_per_viewer_hour: tuple[float, float] = (0.01, 0.15)
    avg_order_value_range: tuple[float, float] = (10.0, 500.0)

    # Product showcase
    products_per_room: tuple[int, int] = (3, 20)
    showcase_interval_seconds: tuple[float, float] = (60.0, 600.0)

    # Kafka settings (optional, for direct publishing)
    kafka_brokers: str = "localhost:9092"
    kafka_enabled: bool = False
    kafka_batch_size: int = 100
    kafka_linger_ms: int = 10

    # File output settings (simulated HDFS)
    file_output_enabled: bool = True
    file_output_dir: str = "data/raw/events"
    file_rotate_interval_seconds: int = 300  # 5 minutes

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"  # "json" or "text"
    metrics_interval_seconds: int = 10

    @classmethod
    def from_file(cls, path: str) -> "SimulatorConfig":
        """Load configuration from a JSON file."""
        with open(path) as f:
            data = json.load(f)
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    @classmethod
    def from_env(cls) -> "SimulatorConfig":
        """Load configuration from environment variables."""
        config = cls()
        for field_name in cls.__dataclass_fields__:
            env_key = f"SIM_{field_name.upper()}"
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

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if not k.startswith("_")}
