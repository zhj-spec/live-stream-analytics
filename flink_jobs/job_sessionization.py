"""Flink Job 6: Sessionization - User watch session grouping.

Groups events by user_id within session windows (30-minute gap).
Outputs per-session summary: rooms visited, watch duration, orders placed.

Sinks to HBase 'user_sessions' table for historical querying.
"""

import uuid
import json
import logging
from datetime import datetime, timezone

from pyflink.datastream import StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import KafkaSource, KafkaOffsetsInitializer
from pyflink.datastream.formats.json import JsonRowDeserializationSchema
from pyflink.common import WatermarkStrategy, Types, Time
from pyflink.datastream.window import SessionWindows
from pyflink.datastream.functions import (
    AggregateFunction, ProcessWindowFunction,
)

from flink_jobs.common.config import FlinkJobConfig

logger = logging.getLogger("flink.sessionization")


class SessionAccumulator:
    """Accumulates all events within a user's session window."""
    def __init__(self):
        self.events = []
        self.start_time = float("inf")
        self.end_time = 0.0
        self.rooms = set()
        self.total_spent = 0.0
        self.comments = 0
        self.orders = 0


class SessionAggregator(AggregateFunction):
    """Aggregate all events for a user session."""

    def create_accumulator(self):
        return SessionAccumulator()

    def add(self, value, acc):
        ts = value.get("timestamp", "")
        try:
            epoch = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except (ValueError, AttributeError):
            epoch = datetime.now(timezone.utc).timestamp()

        room_id = value.get("room_id", "")
        event_type = value.get("event_type", "")

        acc.start_time = min(acc.start_time, epoch)
        acc.end_time = max(acc.end_time, epoch)
        acc.rooms.add(room_id)

        if event_type == "order":
            acc.orders += 1
            payload = value.get("payload", {})
            if isinstance(payload, str):
                payload = json.loads(payload)
            acc.total_spent += float(payload.get("total_amount", 0))
        elif event_type == "comment":
            acc.comments += 1

        acc.events.append(event_type)
        return acc

    def get_result(self, acc):
        return {
            "session_id": str(uuid.uuid4()),
            "start_time": acc.start_time,
            "end_time": acc.end_time,
            "duration_seconds": round(max(0, acc.end_time - acc.start_time), 1),
            "rooms_visited": list(acc.rooms),
            "room_count": len(acc.rooms),
            "event_count": len(acc.events),
            "event_types": {
                "viewer_enter": acc.events.count("viewer_enter"),
                "viewer_leave": acc.events.count("viewer_leave"),
                "comment": acc.comments,
                "order": acc.orders,
            },
            "total_spent": round(acc.total_spent, 2),
        }

    def merge(self, a, b):
        r = SessionAccumulator()
        r.events = a.events + b.events
        r.start_time = min(a.start_time, b.start_time)
        r.end_time = max(a.end_time, b.end_time)
        r.rooms = a.rooms | b.rooms
        r.total_spent = a.total_spent + b.total_spent
        r.comments = a.comments + b.comments
        r.orders = a.orders + b.orders
        return r


def create_sessionization_job(env: StreamExecutionEnvironment, config: FlinkJobConfig):
    """Create user sessionization streaming job.

    Pipeline:
      Kafka(raw_events) → keyBy(user_id) → sessionWindow(30min gap) →
      aggregate(SessionAggregator) → print (→ HBase in production)
    """
    row_type_info = Types.ROW_NAMED(
        ["event_id", "event_type", "timestamp", "room_id", "user_id", "payload"],
        [Types.STRING()] * 6,
    )
    json_deser = JsonRowDeserializationSchema.Builder() \
        .type_info(row_type_info).build()

    source = KafkaSource.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_topics(config.kafka_raw_events_topic) \
        .set_group_id(f"{config.kafka_consumer_group}-session") \
        .set_starting_offsets(KafkaOffsetsInitializer.latest()) \
        .set_value_only_deserializer(json_deser) \
        .build()

    stream = env.from_source(
        source,
        WatermarkStrategy.for_bounded_out_of_orderness(Time.seconds(30)),
        "Kafka Raw Events Source",
    )

    # Key by user_id for per-user session windows
    keyed = stream.key_by(lambda e: e["user_id"])

    # Session window with 30-minute inactivity gap
    windowed = keyed.window(
        SessionWindows.with_gap(Time.seconds(config.default_session_gap_seconds))
    )

    # Aggregate sessions
    sessions_stream = windowed.aggregate(
        SessionAggregator(),
        accumulator_type=Types.PICKLED_BYTE_ARRAY(),
        output_type=Types.MAP(Types.STRING(), Types.STRING()),
    ).name("Aggregate User Sessions")

    # For now, print sessions (in production, sink to HBase)
    sessions_stream.print().name("Print Sessions")

    return sessions_stream


if __name__ == "__main__":
    config = FlinkJobConfig.from_env()
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(config.default_parallelism)
    create_sessionization_job(env, config)
    env.execute("Live Streaming - Sessionization Job")
