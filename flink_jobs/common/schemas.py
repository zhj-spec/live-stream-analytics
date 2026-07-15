"""PyFlink Table API schemas for Kafka event streams.

Defines the table schema mappings between Kafka JSON messages
and Flink Table API / SQL table definitions.
"""

RAW_EVENTS_SCHEMA = {
    "event_id": "STRING",
    "event_type": "STRING",
    "timestamp": "STRING",
    "room_id": "STRING",
    "user_id": "STRING",
    "payload": "STRING",       # JSON string → parsed via UDF in some cases
    "source": "STRING",
    "version": "STRING",
    "proctime": "PROCTIME()",  # Processing-time attribute for windows
    "event_time": "TIMESTAMP(3)",  # Will be computed from timestamp field
}

VIEWER_METRICS_SCHEMA = {
    "room_id": "STRING",
    "window_start": "TIMESTAMP(3)",
    "window_end": "TIMESTAMP(3)",
    "current_viewers": "BIGINT",
    "peak_viewers": "BIGINT",
    "total_enters": "BIGINT",
    "total_leaves": "BIGINT",
    "avg_watch_time_seconds": "DOUBLE",
    "viewer_growth_rate": "DOUBLE",
}

SALES_METRICS_SCHEMA = {
    "room_id": "STRING",
    "window_start": "TIMESTAMP(3)",
    "window_end": "TIMESTAMP(3)",
    "gmv": "DECIMAL(12,2)",
    "order_count": "BIGINT",
    "paying_users": "BIGINT",
    "avg_order_value": "DECIMAL(10,2)",
    "conversion_rate": "DOUBLE",
}

SENTIMENT_METRICS_SCHEMA = {
    "room_id": "STRING",
    "window_start": "TIMESTAMP(3)",
    "window_end": "TIMESTAMP(3)",
    "total_comments": "BIGINT",
    "positive_count": "BIGINT",
    "negative_count": "BIGINT",
    "neutral_count": "BIGINT",
    "positive_ratio": "DOUBLE",
    "negative_ratio": "DOUBLE",
    "neutral_ratio": "DOUBLE",
    "sentiment_score": "DOUBLE",
}

HOT_PRODUCTS_SCHEMA = {
    "product_id": "STRING",
    "product_name": "STRING",
    "category": "STRING",
    "sales_volume": "BIGINT",
    "gmv": "DECIMAL(12,2)",
    "sentiment_score": "DOUBLE",
    "composite_score": "DOUBLE",
    "rank": "INT",
    "window_start": "TIMESTAMP(3)",
}

ANOMALY_ALERT_SCHEMA = {
    "alert_id": "STRING",
    "room_id": "STRING",
    "alert_type": "STRING",
    "severity": "STRING",
    "current_value": "DOUBLE",
    "baseline_value": "DOUBLE",
    "deviation_percent": "DOUBLE",
    "description": "STRING",
    "detected_at": "TIMESTAMP(3)",
}


def build_kafka_source_ddl(
    topic: str,
    schema: dict,
    brokers: str,
    consumer_group: str,
    table_name: str,
    startup_mode: str = "latest-offset",
) -> str:
    """Generate a CREATE TABLE DDL for a Kafka source.

    Args:
        topic: Kafka topic name.
        schema: Column name → type mapping.
        brokers: Kafka broker addresses.
        consumer_group: Consumer group ID.
        table_name: Flink SQL table name.
        startup_mode: 'latest-offset' or 'earliest-offset'.

    Returns:
        DDL SQL string.
    """
    columns = ",\n  ".join(f"`{col}` {dtype}" for col, dtype in schema.items())
    return f"""
CREATE TABLE {table_name} (
  {columns},
  WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
) WITH (
  'connector' = 'kafka',
  'topic' = '{topic}',
  'properties.bootstrap.servers' = '{brokers}',
  'properties.group.id' = '{consumer_group}',
  'scan.startup.mode' = '{startup_mode}',
  'format' = 'json',
  'json.fail-on-missing-field' = 'false',
  'json.ignore-parse-errors' = 'true'
)
"""


def build_kafka_sink_ddl(
    topic: str,
    schema: dict,
    brokers: str,
    table_name: str,
) -> str:
    """Generate a CREATE TABLE DDL for a Kafka sink."""
    columns = ",\n  ".join(f"`{col}` {dtype}" for col, dtype in schema.items())
    return f"""
CREATE TABLE {table_name} (
  {columns}
) WITH (
  'connector' = 'kafka',
  'topic' = '{topic}',
  'properties.bootstrap.servers' = '{brokers}',
  'format' = 'json',
  'sink.partitioner' = 'round-robin'
)
"""
