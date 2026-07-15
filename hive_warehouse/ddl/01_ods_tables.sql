-- ============================================================================
-- Hive ODS Layer (Operational Data Store) DDL
-- Raw event data ingested from simulator/crawler
--
-- Deployment: hadoop03 HiveServer2
-- File format: Parquet with Snappy compression
-- Partition: dt (date string YYYY-MM-DD)
-- ============================================================================

-- Create database
CREATE DATABASE IF NOT EXISTS live_ods
  COMMENT 'Live Streaming E-Commerce ODS Layer - Raw Events'
  LOCATION '/user/hive/warehouse/live_ods.db';

USE live_ods;

-- ----------------------------------------------------------------------------
-- ODS: Raw Live Events (main event stream)
-- One row per event received from Kafka/HDFS
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ods_live_events;
CREATE EXTERNAL TABLE ods_live_events (
    event_id            STRING          COMMENT 'Unique event UUID',
    event_type          STRING          COMMENT 'viewer_enter|viewer_leave|comment|order|product_show|room_start|room_end',
    event_timestamp     BIGINT          COMMENT 'Event time in epoch milliseconds',
    room_id             STRING          COMMENT 'Room identifier',
    user_id             STRING          COMMENT 'User identifier',
    payload             STRING          COMMENT 'Event payload as JSON string',
    source              STRING          COMMENT 'Data source: simulator|crawler_douyin|etc',
    version             STRING          COMMENT 'Event schema version',
    ingest_time         BIGINT          COMMENT 'Ingestion timestamp (epoch ms)'
)
COMMENT 'Raw live streaming event log from Kafka'
PARTITIONED BY (dt STRING COMMENT 'Date partition YYYY-MM-DD')
STORED AS PARQUET
TBLPROPERTIES (
    'parquet.compression' = 'SNAPPY',
    'parquet.block.size' = '134217728'
)
LOCATION '/data/raw/events';

-- ----------------------------------------------------------------------------
-- ODS: Room Master Data (SCD Type 2 - slowly changing dimensions)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ods_live_rooms;
CREATE EXTERNAL TABLE ods_live_rooms (
    room_id             STRING          COMMENT 'Room unique identifier',
    room_name           STRING          COMMENT 'Room display name',
    host_id             STRING          COMMENT 'Host/streamer ID',
    host_name           STRING          COMMENT 'Host display name',
    category            STRING          COMMENT 'Product category',
    platform            STRING          COMMENT 'Platform name',
    start_time          BIGINT          COMMENT 'Session start epoch ms',
    end_time            BIGINT          COMMENT 'Session end epoch ms',
    status              STRING          COMMENT 'live|ended|scheduled',
    tags                ARRAY<STRING>   COMMENT 'Room tags',
    follower_count      INT             COMMENT 'Host follower count',
    created_at          BIGINT          COMMENT 'Record creation epoch ms',
    updated_at          BIGINT          COMMENT 'Record update epoch ms'
)
COMMENT 'Live room master data - SCD Type 2'
PARTITIONED BY (dt STRING)
STORED AS PARQUET
TBLPROPERTIES ('parquet.compression' = 'SNAPPY')
LOCATION '/data/master/rooms';

-- ----------------------------------------------------------------------------
-- ODS: Product Master Data
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ods_live_products;
CREATE EXTERNAL TABLE ods_live_products (
    product_id          STRING          COMMENT 'Product unique identifier',
    product_name        STRING          COMMENT 'Product name',
    category            STRING          COMMENT 'Product category',
    brand               STRING          COMMENT 'Brand name',
    price               DECIMAL(10,2)   COMMENT 'Unit price',
    cost_price          DECIMAL(10,2)   COMMENT 'Cost price',
    stock               INT             COMMENT 'Current stock',
    description         STRING          COMMENT 'Product description',
    image_url           STRING          COMMENT 'Product image URL',
    created_at          BIGINT          COMMENT 'Record creation epoch ms'
)
COMMENT 'Product master data'
PARTITIONED BY (dt STRING)
STORED AS PARQUET
TBLPROPERTIES ('parquet.compression' = 'SNAPPY')
LOCATION '/data/master/products';

-- ----------------------------------------------------------------------------
-- ODS: User Profile Data
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ods_live_users;
CREATE EXTERNAL TABLE ods_live_users (
    user_id             STRING          COMMENT 'User unique identifier',
    nickname            STRING          COMMENT 'User display name',
    gender              STRING          COMMENT 'male|female|unknown',
    age_group           STRING          COMMENT '18-24|25-34|35-44|45+',
    city_tier           STRING          COMMENT 'T1|T2|T3|T4',
    preferences         ARRAY<STRING>   COMMENT 'Preferred categories',
    registration_dt     STRING          COMMENT 'Registration date YYYY-MM-DD',
    last_active_dt      STRING          COMMENT 'Last active date YYYY-MM-DD'
)
COMMENT 'User profile data'
PARTITIONED BY (dt STRING)
STORED AS PARQUET
TBLPROPERTIES ('parquet.compression' = 'SNAPPY')
LOCATION '/data/master/users';
