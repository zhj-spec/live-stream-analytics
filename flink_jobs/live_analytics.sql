-- Flink SQL: Live Streaming Analytics Jobs
-- Submit: sql-client.sh embedded -f live_analytics.sql

-- 1. Kafka Source: Raw Events
CREATE TABLE live_events (
    event_id STRING,
    event_type STRING,
    room_id STRING,
    user_id STRING,
    payload STRING,
    source STRING,
    ts STRING,
    event_time AS TO_TIMESTAMP(ts, 'yyyy-MM-dd''T''HH:mm:ss.SSS''Z'''),
    WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
) WITH (
    'connector' = 'kafka',
    'topic' = 'live_raw_events',
    'properties.bootstrap.servers' = '192.168.16.111:9092,192.168.16.20:9092,192.168.16.3:9092',
    'properties.group.id' = 'flink-sql-analytics',
    'scan.startup.mode' = 'latest-offset',
    'format' = 'json',
    'json.fail-on-missing-field' = 'false',
    'json.ignore-parse-errors' = 'true'
);

-- 2. Viewer Metrics Sink
CREATE TABLE viewer_metrics_sink (
    room_id STRING,
    window_start TIMESTAMP(3),
    current_viewers BIGINT,
    total_enters BIGINT,
    total_leaves BIGINT
) WITH (
    'connector' = 'kafka',
    'topic' = 'live_viewer_metrics',
    'properties.bootstrap.servers' = '192.168.16.111:9092,192.168.16.20:9092,192.168.16.3:9092',
    'format' = 'json'
);

-- 3. Streaming Query: Viewer Metrics
INSERT INTO viewer_metrics_sink
SELECT
    room_id,
    TUMBLE_START(event_time, INTERVAL '10' SECOND) as window_start,
    SUM(CASE WHEN event_type IN ('viewer_enter','room_update','viewer_delta') THEN 1 ELSE 0 END) -
    SUM(CASE WHEN event_type = 'viewer_leave' THEN 1 ELSE 0 END) as current_viewers,
    SUM(CASE WHEN event_type IN ('viewer_enter','room_update','viewer_delta') THEN 1 ELSE 0 END) as total_enters,
    SUM(CASE WHEN event_type = 'viewer_leave' THEN 1 ELSE 0 END) as total_leaves
FROM live_events
WHERE event_type IN ('viewer_enter', 'viewer_leave', 'room_update', 'viewer_delta')
GROUP BY room_id, TUMBLE(event_time, INTERVAL '10' SECOND);
