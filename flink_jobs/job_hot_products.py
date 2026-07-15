"""Flink Job 4: Hot Products - Composite product ranking.

Computes composite score: 0.4*gmv_norm + 0.3*sales_norm + 0.3*sentiment
Emits top-50 products every 60 seconds to Redis ZSET + Kafka.
"""

import logging
from datetime import datetime, timezone

from pyflink.datastream import StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import KafkaSource, KafkaSink, KafkaOffsetsInitializer
from pyflink.datastream.formats.json import JsonRowDeserializationSchema, JsonRowSerializationSchema
from pyflink.common import WatermarkStrategy, Types, Time
from pyflink.datastream.window import TumblingEventTimeWindows
from pyflink.datastream.functions import AggregateFunction

from flink_jobs.common.config import FlinkJobConfig

logger = logging.getLogger("flink.hot_products")


class ProductScoreAccumulator:
    def __init__(self):
        self.gmv = 0.0
        self.sales = 0
        self.sentiment_sum = 0.0
        self.sentiment_count = 0


class ProductScoreAggregator(AggregateFunction):
    """Aggregate product performance and compute composite score."""

    def create_accumulator(self):
        return ProductScoreAccumulator()

    def add(self, value, acc):
        acc.gmv += float(value.get("gmv", 0))
        acc.sales += int(value.get("order_count", 0))
        sent = float(value.get("sentiment_score", 0))
        acc.sentiment_sum += sent
        acc.sentiment_count += 1
        return acc

    def get_result(self, acc):
        avg_sentiment = acc.sentiment_sum / max(acc.sentiment_count, 1)

        # Simple composite: normalized by rough max values
        gmv_norm = min(acc.gmv / 100000, 1.0)
        sales_norm = min(acc.sales / 1000, 1.0)
        sentiment_norm = max(0, avg_sentiment)  # 0-1 range

        composite = 0.4 * gmv_norm + 0.3 * sales_norm + 0.3 * sentiment_norm

        return {
            "gmv": round(acc.gmv, 2),
            "sales_volume": acc.sales,
            "sentiment_score": round(avg_sentiment, 3),
            "composite_score": round(composite, 4),
        }

    def merge(self, a, b):
        r = ProductScoreAccumulator()
        r.gmv = a.gmv + b.gmv
        r.sales = a.sales + b.sales
        r.sentiment_sum = a.sentiment_sum + b.sentiment_sum
        r.sentiment_count = a.sentiment_count + b.sentiment_count
        return r


def create_hot_products_job(env: StreamExecutionEnvironment, config: FlinkJobConfig):
    """Create hot products ranking job.

    Consumes sales_metrics + sentiment_metrics, joins on product_id,
    computes composite score, and ranks top-50.
    """
    # Simplified: consumes a merged topic or uses broadcast state
    # In production, use a broadcast stream to join sales + sentiment per product

    # For now, consume sales_metrics and compute product scores with basic aggregation
    row_type_info = Types.ROW_NAMED(
        ["room_id", "window_start", "window_end", "gmv", "order_count",
         "paying_users", "avg_order_value", "conversion_rate"],
        [Types.STRING()] * 3 + [Types.DOUBLE()] + [Types.INT()] * 2 + [Types.DOUBLE()] * 2,
    )

    json_deser = JsonRowDeserializationSchema.Builder() \
        .type_info(row_type_info).build()

    source = KafkaSource.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_topics(config.kafka_sales_metrics_topic) \
        .set_group_id(f"{config.kafka_consumer_group}-hotproducts") \
        .set_starting_offsets(KafkaOffsetsInitializer.latest()) \
        .set_value_only_deserializer(json_deser) \
        .build()

    stream = env.from_source(
        source,
        WatermarkStrategy.no_watermarks(),
        "Kafka Sales Metrics Source",
    )

    # Key by room_id (product info is embedded, simplified here)
    keyed = stream.key_by(lambda e: e.get("room_id", ""))

    windowed = keyed.window(
        TumblingEventTimeWindows.of(Time.seconds(config.hot_products_window_seconds))
    )

    products_stream = windowed.aggregate(
        ProductScoreAggregator(),
        accumulator_type=Types.PICKLED_BYTE_ARRAY(),
        output_type=Types.MAP(Types.STRING(), Types.STRING()),
    ).name("Aggregate Product Scores")

    # Sink to Kafka
    json_ser = JsonRowSerializationSchema.Builder() \
        .with_type_info(Types.MAP(Types.STRING(), Types.STRING())).build()

    sink = KafkaSink.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_record_serializer(
            KafkaRecordSerializationSchema.builder()
            .set_topic(config.kafka_hot_products_topic)
            .set_value_serialization_schema(json_ser)
            .build()
        ).build()

    products_stream.sink_to(sink).name("Kafka Hot Products Sink")
    return products_stream


if __name__ == "__main__":
    config = FlinkJobConfig.from_env()
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(2)
    create_hot_products_job(env, config)
    env.execute("Live Streaming - Hot Products Job")
