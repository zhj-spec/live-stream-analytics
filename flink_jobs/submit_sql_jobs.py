"""Submit Flink SQL streaming jobs via REST API.
Uses Flink SQL (JVM-native, no Python needed).
"""

import requests
import json
import sys

FLINK_URL = "http://192.168.16.111:8081"
KAFKA_BROKERS = "192.168.16.111:9092,192.168.16.20:9092,192.168.16.3:9092"


def submit_sql_job(name: str, sql: str) -> dict:
    """Submit a Flink SQL job via REST API."""
    # First, check if Flink is running
    r = requests.get(f"{FLINK_URL}/overview", timeout=5)
    if r.status_code != 200:
        return {"error": f"Flink not available: {r.status_code}"}

    # Submit the job as a JAR-less SQL job
    # Flink 2.x supports SQL submission via /jars/upload or directly
    job_data = {
        "sql": sql,
        "name": name,
    }

    # Try the SQL gateway endpoint
    try:
        r = requests.post(
            f"{FLINK_URL}/v1/jobs",
            json={
                "statement": sql,
                "name": name,
            },
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        if r.status_code == 200:
            return {"status": "submitted", "response": r.json()}
    except Exception:
        pass

    # Fallback: print SQL for manual submission
    return {
        "status": "manual",
        "sql": sql,
        "note": "Submit via Flink SQL Client: sql-client.sh -f job.sql",
    }


def create_kafka_source_ddl(topic: str, table_name: str) -> str:
    """Generate CREATE TABLE DDL for Kafka source."""
    return f"""
CREATE TABLE {table_name} (
    event_id STRING,
    event_type STRING,
    `timestamp` STRING,
    room_id STRING,
    user_id STRING,
    payload STRING,
    source STRING,
    `version` STRING,
    event_time AS TO_TIMESTAMP(`timestamp`),
    WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
) WITH (
    'connector' = 'kafka',
    'topic' = '{topic}',
    'properties.bootstrap.servers' = '{KAFKA_BROKERS}',
    'properties.group.id' = 'flink-sql-analytics',
    'scan.startup.mode' = 'latest-offset',
    'format' = 'json',
    'json.fail-on-missing-field' = 'false',
    'json.ignore-parse-errors' = 'true'
)
"""


def viewer_metrics_job_sql() -> str:
    """SQL for real-time viewer count aggregation."""
    return f"""
{create_kafka_source_ddl('live_raw_events', 'live_events')}

CREATE TABLE viewer_metrics_sink (
    room_id STRING,
    window_start TIMESTAMP(3),
    window_end TIMESTAMP(3),
    current_viewers BIGINT,
    total_enters BIGINT,
    total_leaves BIGINT
) WITH (
    'connector' = 'kafka',
    'topic' = 'live_viewer_metrics',
    'properties.bootstrap.servers' = '{KAFKA_BROKERS}',
    'format' = 'json'
);

INSERT INTO viewer_metrics_sink
SELECT
    room_id,
    TUMBLE_START(event_time, INTERVAL '10' SECOND) as window_start,
    TUMBLE_END(event_time, INTERVAL '10' SECOND) as window_end,
    SUM(CASE WHEN event_type = 'viewer_enter' THEN 1 ELSE 0 END) -
    SUM(CASE WHEN event_type = 'viewer_leave' THEN 1 ELSE 0 END) as current_viewers,
    SUM(CASE WHEN event_type = 'viewer_enter' THEN 1 ELSE 0 END) as total_enters,
    SUM(CASE WHEN event_type = 'viewer_leave' THEN 1 ELSE 0 END) as total_leaves
FROM live_events
WHERE event_type IN ('viewer_enter', 'viewer_leave')
GROUP BY room_id, TUMBLE(event_time, INTERVAL '10' SECOND);
"""


def sales_metrics_job_sql() -> str:
    """SQL for real-time sales aggregation."""
    return f"""
{create_kafka_source_ddl('live_raw_events', 'live_events')}

CREATE TABLE sales_metrics_sink (
    room_id STRING,
    window_start TIMESTAMP(3),
    gmv DECIMAL(12,2),
    order_count BIGINT,
    avg_order_value DECIMAL(10,2)
) WITH (
    'connector' = 'kafka',
    'topic' = 'live_sales_metrics',
    'properties.bootstrap.servers' = '{KAFKA_BROKERS}',
    'format' = 'json'
);

INSERT INTO sales_metrics_sink
SELECT
    room_id,
    TUMBLE_START(event_time, INTERVAL '10' SECOND) as window_start,
    CAST(SUM(CAST(JSON_VALUE(payload, '$.total_amount') AS DOUBLE)) AS DECIMAL(12,2)) as gmv,
    COUNT(*) as order_count,
    CAST(SUM(CAST(JSON_VALUE(payload, '$.total_amount') AS DOUBLE)) / COUNT(*) AS DECIMAL(10,2)) as avg_order_value
FROM live_events
WHERE event_type = 'order'
GROUP BY room_id, TUMBLE(event_time, INTERVAL '10' SECOND);
"""


def sentiment_job_sql() -> str:
    """SQL for real-time comment sentiment analysis."""
    return f"""
{create_kafka_source_ddl('live_raw_events', 'live_events')}

CREATE TABLE sentiment_metrics_sink (
    room_id STRING,
    window_start TIMESTAMP(3),
    total_comments BIGINT,
    positive_count BIGINT,
    negative_count BIGINT,
    sentiment_score DOUBLE
) WITH (
    'connector' = 'kafka',
    'topic' = 'live_sentiment_metrics',
    'properties.bootstrap.servers' = '{KAFKA_BROKERS}',
    'format' = 'json'
);

INSERT INTO sentiment_metrics_sink
SELECT
    room_id,
    TUMBLE_START(event_time, INTERVAL '1' MINUTE) as window_start,
    COUNT(*) as total_comments,
    SUM(CASE WHEN JSON_VALUE(payload, '$.text') LIKE '%好%'
             OR JSON_VALUE(payload, '$.text') LIKE '%棒%'
             OR JSON_VALUE(payload, '$.text') LIKE '%喜欢%'
             OR JSON_VALUE(payload, '$.text') LIKE '%划算%'
             THEN 1 ELSE 0 END) as positive_count,
    SUM(CASE WHEN JSON_VALUE(payload, '$.text') LIKE '%差%'
             OR JSON_VALUE(payload, '$.text') LIKE '%贵%'
             OR JSON_VALUE(payload, '$.text') LIKE '%烂%'
             THEN 1 ELSE 0 END) as negative_count,
    CAST(
        (SUM(CASE WHEN JSON_VALUE(payload, '$.text') LIKE '%好%' OR JSON_VALUE(payload, '$.text') LIKE '%棒%' OR JSON_VALUE(payload, '$.text') LIKE '%喜欢%' OR JSON_VALUE(payload, '$.text') LIKE '%划算%' THEN 1 ELSE 0 END) -
         SUM(CASE WHEN JSON_VALUE(payload, '$.text') LIKE '%差%' OR JSON_VALUE(payload, '$.text') LIKE '%贵%' OR JSON_VALUE(payload, '$.text') LIKE '%烂%' THEN 1 ELSE 0 END))
        / CAST(COUNT(*) AS DOUBLE)
    AS DOUBLE) as sentiment_score
FROM live_events
WHERE event_type = 'comment'
GROUP BY room_id, TUMBLE(event_time, INTERVAL '1' MINUTE);
"""


if __name__ == "__main__":
    print("Flink SQL Jobs for Live Analytics")
    print("=================================")
    print(f"Flink: {FLINK_URL}")
    print(f"Kafka: {KAFKA_BROKERS}")
    print()

    jobs = [
        ("Viewer Metrics", viewer_metrics_job_sql()),
        ("Sales Aggregation", sales_metrics_job_sql()),
        ("Sentiment Analysis", sentiment_job_sql()),
    ]

    for name, sql in jobs:
        print(f"Submitting: {name}...", end=" ")
        result = submit_sql_job(name, sql)
        status = result.get("status", "error")
        print(status)
        if status == "manual":
            # Save SQL to file for manual submission
            filename = f"d:/livedata/flink_jobs/{name.lower().replace(' ', '_')}.sql"
            with open(filename, "w") as f:
                f.write(sql)
            print(f"  SQL saved to {filename}")
            print(f"  Submit manually on hadoop01:")
            print(f"  /opt/bigdata/flink/bin/sql-client.sh -f {name.lower().replace(' ', '_')}.sql")
        print()

    print("Done!")
