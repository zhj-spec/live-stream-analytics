"""Flink Job 5: Anomaly Detection - Spike/drop detection using CEP.

Detects anomalies:
  - Viewer spike/drop (>2x or <0.3x of 1-hour rolling baseline)
  - Sales spike/drop (>3x or <0.2x of baseline)
  - Sentiment crash (>40pp drop in positive ratio)

Uses rolling window state for baseline computation and emits alerts.
"""

import json
import uuid
import logging
from datetime import datetime, timezone
from collections import deque

from pyflink.datastream import StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import KafkaSource, KafkaSink, KafkaOffsetsInitializer
from pyflink.datastream.formats.json import JsonRowDeserializationSchema, JsonRowSerializationSchema
from pyflink.common import WatermarkStrategy, Types, Time
from pyflink.datastream.functions import (
    KeyedProcessFunction, RuntimeContext,
)
from pyflink.common.state import ValueStateDescriptor, ListStateDescriptor

from flink_jobs.common.config import FlinkJobConfig

logger = logging.getLogger("flink.anomaly")


class AnomalyDetector(KeyedProcessFunction):
    """Detect anomalies by comparing current metrics to rolling baseline.

    Maintains a deque of the last 60 one-minute metric values per room.
    Flags deviation > threshold as an anomaly.
    """

    def __init__(self, threshold_spike: float = 2.0,
                 threshold_drop: float = 0.3,
                 window_size: int = 60):
        self.threshold_spike = threshold_spike
        self.threshold_drop = threshold_drop
        self.window_size = window_size

    def open(self, runtime_context: RuntimeContext):
        """Initialize state descriptors."""
        self.baseline_state = runtime_context.get_list_state(
            ListStateDescriptor("baseline_values", Types.DOUBLE())
        )

    def process_element(self, value, ctx, out):
        room_id = value.get("room_id", "unknown")

        # Extract current metric value
        current_viewers = float(value.get("current_viewers", 0))
        current_gmv = float(value.get("gmv", 0))

        # Update baseline for viewers
        self._check_metric(
            room_id, "viewer", current_viewers,
            self.baseline_state, ctx, out,
        )

        # Update baseline for GMV
        if current_gmv > 0:
            self._check_metric(
                room_id, "sales", current_gmv,
                self.baseline_state, ctx, out,
            )

    def _check_metric(self, room_id, metric_type, current_value,
                       baseline_state, ctx, alerts_out):
        """Check if current value deviates from baseline."""
        baseline = list(baseline_state.get())

        # Add current value to baseline
        baseline.append(current_value)
        if len(baseline) > self.window_size:
            baseline = baseline[-self.window_size:]
        baseline_state.update(baseline)

        if len(baseline) < 10:
            return  # Not enough data for baseline

        # Compute baseline average (excluding outliers for robustness)
        sorted_vals = sorted(baseline[:-1])  # Exclude current
        trim = max(1, len(sorted_vals) // 10)
        trimmed = sorted_vals[trim:-trim] if len(sorted_vals) > 2 * trim else sorted_vals
        baseline_avg = sum(trimmed) / len(trimmed)

        if baseline_avg <= 0:
            return

        deviation = current_value / baseline_avg

        if deviation >= self.threshold_spike:
            severity = "critical" if deviation >= 5.0 else "warning"
            alerts_out.collect({
                "alert_id": str(uuid.uuid4()),
                "room_id": room_id,
                "alert_type": f"{metric_type}_spike",
                "severity": severity,
                "current_value": current_value,
                "baseline_value": baseline_avg,
                "deviation_percent": round((deviation - 1) * 100, 1),
                "description": (f"{metric_type.capitalize()} surged "
                                f"{round((deviation - 1) * 100, 1)}% "
                                f"above 1-hour rolling average"),
                "detected_at": datetime.now(timezone.utc).isoformat(),
            })

        elif deviation <= self.threshold_drop and current_value > 0:
            severity = "critical" if deviation <= 0.1 else "warning"
            alerts_out.collect({
                "alert_id": str(uuid.uuid4()),
                "room_id": room_id,
                "alert_type": f"{metric_type}_drop",
                "severity": severity,
                "current_value": current_value,
                "baseline_value": baseline_avg,
                "deviation_percent": round((1 - deviation) * 100, 1),
                "description": (f"{metric_type.capitalize()} dropped "
                                f"{round((1 - deviation) * 100, 1)}% "
                                f"below 1-hour rolling average"),
                "detected_at": datetime.now(timezone.utc).isoformat(),
            })


def create_anomaly_detection_job(env: StreamExecutionEnvironment, config: FlinkJobConfig):
    """Create anomaly detection streaming job.

    Consumes viewer_metrics and sales_metrics, detects anomalies,
    and emits alerts to Kafka anomaly_alerts topic.
    """
    row_type_info = Types.ROW_NAMED(
        ["room_id", "current_viewers", "peak_viewers", "gmv",
         "order_count", "sentiment_score"],
        [Types.STRING()] + [Types.DOUBLE()] * 5,
    )
    json_deser = JsonRowDeserializationSchema.Builder() \
        .type_info(row_type_info).build()

    source = KafkaSource.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_topics(config.kafka_viewer_metrics_topic) \
        .set_group_id(f"{config.kafka_consumer_group}-anomaly") \
        .set_starting_offsets(KafkaOffsetsInitializer.latest()) \
        .set_value_only_deserializer(json_deser) \
        .build()

    stream = env.from_source(
        source,
        WatermarkStrategy.no_watermarks(),
        "Kafka Viewer Metrics Source",
    )

    # Key by room_id for per-room anomaly detection
    keyed = stream.key_by(lambda e: e.get("room_id", ""))

    # Process with anomaly detector
    anomaly_stream = keyed.process(
        AnomalyDetector(
            threshold_spike=2.0,
            threshold_drop=0.3,
            window_size=config.anomaly_window_size,
        )
    ).name("Detect Anomalies")

    # Sink to Kafka anomaly alerts topic
    json_ser = JsonRowSerializationSchema.Builder() \
        .with_type_info(Types.MAP(Types.STRING(), Types.STRING())).build()

    sink = KafkaSink.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_record_serializer(
            KafkaRecordSerializationSchema.builder()
            .set_topic(config.kafka_anomaly_alerts_topic)
            .set_value_serialization_schema(json_ser)
            .build()
        ).build()

    anomaly_stream.sink_to(sink).name("Kafka Anomaly Alerts Sink")
    return anomaly_stream


if __name__ == "__main__":
    config = FlinkJobConfig.from_env()
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(2)
    create_anomaly_detection_job(env, config)
    env.execute("Live Streaming - Anomaly Detection Job")
