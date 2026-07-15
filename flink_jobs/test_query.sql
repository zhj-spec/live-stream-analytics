SET 'sql-client.execution.result-mode' = 'tableau';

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
    'properties.group.id' = 'flink-sql-test',
    'scan.startup.mode' = 'earliest-offset',
    'format' = 'json',
    'json.fail-on-missing-field' = 'false',
    'json.ignore-parse-errors' = 'true'
);

SELECT event_type, COUNT(*) as cnt FROM live_events GROUP BY event_type;
