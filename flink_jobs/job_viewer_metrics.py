"""Flink Job 1: Viewer Metrics - Real-time viewer count aggregation.

Computes per-room viewer statistics using tumbling windows:
  - current_viewers (enter - leave)
  - peak_viewers
  - total_enters / total_leaves
  - avg_watch_time
  - viewer_growth_rate

Sinks results to:
  - Redis (for dashboard real-time reads)
  - Kafka topic 'live_viewer_metrics'
"""

import json
import logging
from datetime import datetime, timezone

from pyflink.datastream import StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import (
    KafkaSource, KafkaSink, KafkaOffsetsInitializer,
)
from pyflink.datastream.formats.json import JsonRowDeserializationSchema, JsonRowSerializationSchema
from pyflink.common import WatermarkStrategy, Types, Time
from pyflink.common.watermark_strategy import TimestampAssigner
from pyflink.datastream.window import TumblingEventTimeWindows
from pyflink.datastream.functions import (
    AggregateFunction, ProcessWindowFunction, MapFunction,
)

from flink_jobs.common.config import FlinkJobConfig

logger = logging.getLogger("flink.viewer_metrics")


class ViewerAccumulator:
    """Accumulator for viewer metrics within a window."""
    def __init__(self):
        self.enters = 0
        self.leaves = 0
        self.current = 0
        self.peak = 0
        self.total_watch_time = 0.0


class ViewerAggregator(AggregateFunction):
    """Aggregate viewer enter/leave events into window metrics."""

    def create_accumulator(self):
        return ViewerAccumulator()

    def add(self, value, acc):
        event_type = value.get("event_type", "")
        if event_type == "viewer_enter":
            acc.enters += 1
            acc.current += 1
        elif event_type == "viewer_leave":
            acc.leaves += 1
            acc.current = max(0, acc.current - 1)
            watch_time = value.get("payload", {}).get("watch_duration_seconds", 0)
            acc.total_watch_time += watch_time
        acc.peak = max(acc.peak, acc.current)
        return acc

    def get_result(self, acc):
        total = max(acc.enters, 1)
        avg_watch = acc.total_watch_time / max(acc.leaves, 1)
        growth = (acc.enters - acc.leaves) / max(acc.enters, 1)

        return {
            "current_viewers": acc.current,
            "peak_viewers": acc.peak,
            "total_enters": acc.enters,
            "total_leaves": acc.leaves,
            "avg_watch_time_seconds": round(avg_watch, 1),
            "viewer_growth_rate": round(growth, 3),
        }

    def merge(self, a, b):
        result = ViewerAccumulator()
        result.enters = a.enters + b.enters
        result.leaves = a.leaves + b.leaves
        result.current = max(a.current, b.current)
        result.peak = max(a.peak, b.peak)
        result.total_watch_time = a.total_watch_time + b.total_watch_time
        return result


class MetricEnricher(MapFunction):
    """Enrich metrics with room_id, window timestamps, and metadata."""

    def __init__(self, room_id: str, window_start, window_end):
        self.room_id = room_id
        self.window_start = window_start
        self.window_end = window_end

    def map(self, value):
        return {
            "room_id": self.room_id,
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat(),
            **value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def create_viewer_metrics_job(env: StreamExecutionEnvironment, config: FlinkJobConfig):
    """Create and return the viewer metrics streaming job.

    Pipeline:
      Kafka(raw_events) → filter(viewer_enter/leave) → keyBy(room_id) →
      window(10s tumbling) → aggregate(ViewerAggregator) →
      Kafka(viewer_metrics) + Redis sink
    """
    # Deserialization schema for raw events
    row_type_info = Types.ROW_NAMED(
        ["event_id", "event_type", "timestamp", "room_id", "user_id", "payload"],
        [Types.STRING(), Types.STRING(), Types.STRING(), Types.STRING(),
         Types.STRING(), Types.STRING()],
    )
    json_deser = JsonRowDeserializationSchema.Builder() \
        .type_info(row_type_info).build()

    # Kafka source
    source = KafkaSource.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_topics(config.kafka_raw_events_topic) \
        .set_group_id(f"{config.kafka_consumer_group}-viewer") \
        .set_starting_offsets(KafkaOffsetsInitializer.latest()) \
        .set_value_only_deserializer(json_deser) \
        .build()

    stream = env.from_source(
        source,
        WatermarkStrategy.for_bounded_out_of_orderness(Time.seconds(30))
        .with_timestamp_assigner(TimestampAssigner()),
        "Kafka Raw Events Source",
    )

    # Filter viewer events
    viewer_stream = stream.filter(
        lambda e: e["event_type"] in ("viewer_enter", "viewer_leave")
    ).name("Filter Viewer Events")

    # Key by room_id
    keyed_stream = viewer_stream.key_by(lambda e: e["room_id"])

    # Apply 10-second tumbling window
    windowed = keyed_stream.window(
        TumblingEventTimeWindows.of(Time.seconds(config.viewer_metrics_window_seconds))
    )

    # Aggregate viewer metrics
    metrics_stream = windowed.aggregate(
        ViewerAggregator(),
        accumulator_type=Types.PICKLED_BYTE_ARRAY(),
        output_type=Types.MAP(Types.STRING(), Types.STRING()),
    ).name("Aggregate Viewer Metrics")

    # Sink to Kafka
    json_ser = JsonRowSerializationSchema.Builder() \
        .with_type_info(Types.MAP(Types.STRING(), Types.STRING())).build()

    sink = KafkaSink.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_record_serializer(
            KafkaRecordSerializationSchema.builder()
            .set_topic(config.kafka_viewer_metrics_topic)
            .set_value_serialization_schema(json_ser)
            .build()
        ).build()

    metrics_stream.sink_to(sink).name("Kafka Viewer Metrics Sink")

    return metrics_stream


if __name__ == "__main__":
    config = FlinkJobConfig.from_env()
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(config.default_parallelism)

    create_viewer_metrics_job(env, config)

    logger.info("Starting Viewer Metrics Job...")
    env.execute("Live Streaming - Viewer Metrics Job")
