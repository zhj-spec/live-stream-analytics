-- ============================================================================
-- Hive DWS Layer (Data Warehouse Summary) DDL
-- Hourly/daily aggregated metrics for business analysis
-- ============================================================================

CREATE DATABASE IF NOT EXISTS live_dws
  COMMENT 'Live Streaming E-Commerce DWS Layer - Aggregated Metrics'
  LOCATION '/user/hive/warehouse/live_dws.db';

USE live_dws;

-- ----------------------------------------------------------------------------
-- DWS: Room Hourly Statistics
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dws_room_hourly;
CREATE TABLE dws_room_hourly (
    room_id             STRING          COMMENT 'Room identifier',
    hour_slot           STRING          COMMENT 'Hour slot YYYY-MM-DD-HH',
    category            STRING          COMMENT 'Room category',
    host_id             STRING          COMMENT 'Host identifier',
    -- Viewer metrics
    avg_viewers         DOUBLE          COMMENT 'Average concurrent viewers',
    peak_viewers        INT             COMMENT 'Peak concurrent viewers',
    total_enters        INT             COMMENT 'Total viewer enters',
    total_leaves        INT             COMMENT 'Total viewer leaves',
    avg_watch_seconds   DOUBLE          COMMENT 'Average watch duration',
    -- Sales metrics
    order_count         INT             COMMENT 'Total orders',
    gmv                 DECIMAL(12,2)   COMMENT 'Gross merchandise volume',
    paying_users        INT             COMMENT 'Unique paying users',
    conversion_rate     DOUBLE          COMMENT 'Conversion rate (paying/enters)',
    avg_order_value     DECIMAL(10,2)   COMMENT 'Average order value',
    -- Engagement metrics
    comment_count       INT             COMMENT 'Total comments',
    like_count          INT             COMMENT 'Total likes',
    share_count         INT             COMMENT 'Total shares',
    -- Derived metrics
    gmv_per_minute      DECIMAL(10,2)   COMMENT 'GMV per minute'
)
COMMENT 'Room hourly aggregated statistics'
PARTITIONED BY (dt STRING COMMENT 'YYYY-MM-DD')
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- DWS: Product Hourly Statistics
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dws_product_hourly;
CREATE TABLE dws_product_hourly (
    product_id          STRING          COMMENT 'Product identifier',
    product_name        STRING          COMMENT 'Product name',
    category            STRING          COMMENT 'Product category',
    hour_slot           STRING          COMMENT 'Hour slot YYYY-MM-DD-HH',
    -- Sales
    sales_volume        INT             COMMENT 'Total units sold',
    gmv                 DECIMAL(12,2)   COMMENT 'Total GMV',
    order_count         INT             COMMENT 'Total order count',
    -- Exposure
    show_count          INT             COMMENT 'Times shown in rooms',
    mention_count       INT             COMMENT 'Times mentioned in comments',
    room_count          INT             COMMENT 'Distinct rooms featuring this product',
    -- Sentiment
    positive_mentions   INT             COMMENT 'Positive comment mentions',
    negative_mentions   INT             COMMENT 'Negative comment mentions',
    sentiment_score     DOUBLE          COMMENT 'Sentiment score (-1.0 to 1.0)'
)
COMMENT 'Product hourly aggregated statistics'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- DWS: User Behavior Daily
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dws_user_behavior_daily;
CREATE TABLE dws_user_behavior_daily (
    user_id             STRING          COMMENT 'User identifier',
    gender              STRING          COMMENT 'Gender',
    age_group           STRING          COMMENT 'Age group',
    city_tier           STRING          COMMENT 'City tier',
    -- Behavior
    sessions_count      INT             COMMENT 'Number of watch sessions',
    total_watch_seconds BIGINT          COMMENT 'Total watch time',
    rooms_visited       INT             COMMENT 'Distinct rooms visited',
    comments_posted     INT             COMMENT 'Total comments posted',
    orders_placed       INT             COMMENT 'Total orders placed',
    total_spent         DECIMAL(12,2)   COMMENT 'Total amount spent',
    avg_session_seconds DOUBLE          COMMENT 'Average session length',
    favorite_category   STRING          COMMENT 'Most visited category'
)
COMMENT 'User behavior daily aggregation'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- DWS: Platform Hourly (global view)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dws_platform_hourly;
CREATE TABLE dws_platform_hourly (
    hour_slot           STRING          COMMENT 'Hour slot YYYY-MM-DD-HH',
    active_rooms        INT             COMMENT 'Active rooms count',
    total_viewers       BIGINT          COMMENT 'Total concurrent viewers',
    total_orders        BIGINT          COMMENT 'Total orders',
    total_gmv           DECIMAL(14,2)   COMMENT 'Total GMV',
    total_comments      BIGINT          COMMENT 'Total comments',
    avg_conversion_rate DOUBLE          COMMENT 'Average conversion rate',
    platform_sentiment  DOUBLE          COMMENT 'Overall sentiment score',
    top_category        STRING          COMMENT 'Top category by GMV',
    top_product_id      STRING          COMMENT 'Top product ID by sales volume'
)
COMMENT 'Platform-level hourly statistics'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');
