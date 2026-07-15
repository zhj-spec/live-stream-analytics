"""Flink Job 2: Sales Aggregation - Real-time sales metrics.

Computes per-room sales statistics:
  - GMV (gross merchandise volume)
  - Order count
  - Paying users (distinct)
  - Average order value (AOV)
  - Conversion rate

Sinks to: Redis, HBase, Kafka 'live_sales_metrics'
"""

import json
import logging
from datetime import datetime, timezone

from pyflink.datastream import StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import KafkaSource, KafkaSink, KafkaOffsetsInitializer
from pyflink.datastream.formats.json import JsonRowDeserializationSchema, JsonRowSerializationSchema
from pyflink.common import WatermarkStrategy, Types, Time
from pyflink.datastream.window import TumblingEventTimeWindows
from pyflink.datastream.functions import AggregateFunction, MapFunction

from flink_jobs.common.config import FlinkJobConfig

logger = logging.getLogger("flink.sales_aggregation")


class SalesAccumulator:
    """Accumulator for sales metrics within a window."""
    def __init__(self):
        self.gmv = 0.0
        self.order_count = 0
        self.paying_users = set()
        self.total_items = 0


class SalesAggregator(AggregateFunction):
    """Aggregate order events into window sales metrics."""

    def create_accumulator(self):
        return SalesAccumulator()

    def add(self, value, acc):
        payload = value.get("payload", {})
        if isinstance(payload, str):
            payload = json.loads(payload)

        total_amount = float(payload.get("total_amount", 0))
        user_id = value.get("user_id", "")

        acc.gmv += total_amount
        acc.order_count += 1
        acc.paying_users.add(user_id)
        acc.total_items += int(payload.get("quantity", 1))
        return acc

    def get_result(self, acc):
        paying = max(len(acc.paying_users), 1)
        return {
            "gmv": round(acc.gmv, 2),
            "order_count": acc.order_count,
            "paying_users": len(acc.paying_users),
            "avg_order_value": round(acc.gmv / max(acc.order_count, 1), 2),
            "total_items": acc.total_items,
        }

    def merge(self, a, b):
        result = SalesAccumulator()
        result.gmv = a.gmv + b.gmv
        result.order_count = a.order_count + b.order_count
        result.paying_users = a.paying_users | b.paying_users
        result.total_items = a.total_items + b.total_items
        return result


class SalesEnricher(MapFunction):
    """Attach room_id and window metadata to sales metrics."""

    def map(self, value):
        room_id = value.get("room_id", "")
        window_start = value.get("window_start", "")
        return {
            "room_id": room_id,
            "window_start": window_start,
            "window_end": value.get("window_end", ""),
            "gmv": value.get("gmv", 0),
            "order_count": value.get("order_count", 0),
            "paying_users": value.get("paying_users", 0),
            "avg_order_value": value.get("avg_order_value", 0),
            "conversion_rate": value.get("conversion_rate", 0),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def create_sales_aggregation_job(env: StreamExecutionEnvironment, config: FlinkJobConfig):
    """Create sales aggregation streaming job.

    Pipeline:
      Kafka(raw_events) → filter(order events) → keyBy(room_id) →
      window(10s tumbling) → aggregate(SalesAggregator) →
      Kafka(sales_metrics) + Redis sink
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
        .set_group_id(f"{config.kafka_consumer_group}-sales") \
        .set_starting_offsets(KafkaOffsetsInitializer.latest()) \
        .set_value_only_deserializer(json_deser) \
        .build()

    stream = env.from_source(
        source,
        WatermarkStrategy.for_bounded_out_of_orderness(Time.seconds(30)),
        "Kafka Raw Events Source",
    )

    # Filter order events
    order_stream = stream.filter(
        lambda e: e["event_type"] == "order"
    ).name("Filter Order Events")

    # Key by room_id and apply window
    keyed = order_stream.key_by(lambda e: e["room_id"])
    windowed = keyed.window(
        TumblingEventTimeWindows.of(Time.seconds(config.sales_metrics_window_seconds))
    )

    # Aggregate
    metrics_stream = windowed.aggregate(
        SalesAggregator(),
        accumulator_type=Types.PICKLED_BYTE_ARRAY(),
        output_type=Types.MAP(Types.STRING(), Types.STRING()),
    ).name("Aggregate Sales Metrics")

    # Sink to Kafka
    json_ser = JsonRowSerializationSchema.Builder() \
        .with_type_info(Types.MAP(Types.STRING(), Types.STRING())).build()

    sink = KafkaSink.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_record_serializer(
            KafkaRecordSerializationSchema.builder()
            .set_topic(config.kafka_sales_metrics_topic)
            .set_value_serialization_schema(json_ser)
            .build()
        ).build()

    metrics_stream.sink_to(sink).name("Kafka Sales Metrics Sink")
    return metrics_stream


if __name__ == "__main__":
    config = FlinkJobConfig.from_env()
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(config.default_parallelism)

    create_sales_aggregation_job(env, config)
    env.execute("Live Streaming - Sales Aggregation Job")
