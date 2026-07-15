-- ============================================================================
-- Hive ADS Layer (Application Data Service) DDL
-- Business-facing reports and dashboards
-- ============================================================================

CREATE DATABASE IF NOT EXISTS live_ads
  COMMENT 'Live Streaming E-Commerce ADS Layer - Application Reports'
  LOCATION '/user/hive/warehouse/live_ads.db';

USE live_ads;

-- ----------------------------------------------------------------------------
-- ADS: Daily GMV Report
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ads_daily_gmv_report;
CREATE TABLE ads_daily_gmv_report (
    dt                  STRING          COMMENT 'Date YYYY-MM-DD',
    category            STRING          COMMENT 'Product category',
    room_count          INT             COMMENT 'Rooms in this category',
    total_gmv           DECIMAL(14,2)   COMMENT 'Total GMV',
    total_orders        BIGINT          COMMENT 'Total orders',
    avg_gmv_per_room    DECIMAL(12,2)   COMMENT 'Average GMV per room',
    avg_gmv_per_order   DECIMAL(10,2)   COMMENT 'Average order value',
    gmv_growth_vs_yesterday DOUBLE      COMMENT 'GMV growth vs yesterday (percentage)',
    gmv_rank            INT             COMMENT 'GMV rank within categories'
)
COMMENT 'Daily GMV report by category'
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- ADS: Hot Products Ranking
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ads_hot_products_ranking;
CREATE TABLE ads_hot_products_ranking (
    dt                  STRING          COMMENT 'Date YYYY-MM-DD',
    rank                INT             COMMENT 'Rank position',
    product_id          STRING          COMMENT 'Product identifier',
    product_name        STRING          COMMENT 'Product name',
    category            STRING          COMMENT 'Product category',
    sales_volume        INT             COMMENT 'Units sold',
    gmv                 DECIMAL(12,2)   COMMENT 'Total GMV',
    sentiment_score     DOUBLE          COMMENT 'Sentiment score',
    composite_score     DOUBLE          COMMENT 'Composite score (0.4*gmv_norm + 0.3*sales_norm + 0.3*sentiment)',
    trend               STRING          COMMENT 'up|down|stable vs previous period'
)
COMMENT 'Hot products ranking (daily top-50)'
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- ADS: Conversion Funnel
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ads_conversion_funnel;
CREATE TABLE ads_conversion_funnel (
    dt                  STRING          COMMENT 'Date YYYY-MM-DD',
    step                STRING          COMMENT 'enter_room|watch_5min|view_product|add_cart|place_order|pay',
    user_count          BIGINT         COMMENT 'Number of users at this step',
    step_conversion     DOUBLE          COMMENT 'This step / previous step conversion',
    overall_conversion  DOUBLE          COMMENT 'This step / enter_room conversion'
)
COMMENT 'Conversion funnel analysis'
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- ADS: Room Performance Scorecard
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ads_room_performance;
CREATE TABLE ads_room_performance (
    dt                  STRING          COMMENT 'Date YYYY-MM-DD',
    room_id             STRING          COMMENT 'Room identifier',
    room_name           STRING          COMMENT 'Room name',
    category            STRING          COMMENT 'Category',
    host_name           STRING          COMMENT 'Host name',
    duration_minutes    INT             COMMENT 'Total live duration',
    peak_viewers        INT             COMMENT 'Peak concurrent viewers',
    avg_viewers         DOUBLE          COMMENT 'Average viewers',
    total_gmv           DECIMAL(12,2)   COMMENT 'Total GMV',
    gmv_per_hour        DECIMAL(10,2)   COMMENT 'GMV per hour',
    conversion_rate     DOUBLE          COMMENT 'Order conversion rate',
    sentiment_score     DOUBLE          COMMENT 'Comment sentiment score',
    performance_score   DOUBLE          COMMENT 'Composite performance score',
    rank                INT             COMMENT 'Overall rank'
)
COMMENT 'Room performance scorecard'
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- ADS: Sentiment Trend
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ads_sentiment_trend;
CREATE TABLE ads_sentiment_trend (
    dt                  STRING          COMMENT 'Date YYYY-MM-DD',
    hour_slot           STRING          COMMENT 'Hour slot YYYY-MM-DD-HH',
    category            STRING          COMMENT 'Product category',
    positive_ratio      DOUBLE          COMMENT 'Positive comment ratio',
    negative_ratio      DOUBLE          COMMENT 'Negative comment ratio',
    neutral_ratio       DOUBLE          COMMENT 'Neutral comment ratio',
    total_comments      BIGINT          COMMENT 'Total comment count',
    sentiment_score     DOUBLE          COMMENT 'Overall sentiment score',
    top_positive_keywords ARRAY<STRING> COMMENT 'Top positive keywords',
    top_negative_keywords ARRAY<STRING> COMMENT 'Top negative keywords'
)
COMMENT 'Sentiment trend analysis'
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- ADS: Real-time Dashboard Snapshot (rebuilt every 30s)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ads_dashboard_snapshot;
CREATE TABLE ads_dashboard_snapshot (
    snapshot_time       TIMESTAMP       COMMENT 'Snapshot timestamp',
    active_rooms        INT             COMMENT 'Currently live rooms',
    total_viewers       BIGINT          COMMENT 'Total concurrent viewers across platform',
    today_gmv           DECIMAL(14,2)   COMMENT 'Today cumulative GMV',
    today_orders        BIGINT          COMMENT 'Today cumulative orders',
    avg_conversion      DOUBLE          COMMENT 'Average conversion rate today',
    platform_sentiment  DOUBLE          COMMENT 'Overall platform sentiment',
    top_rooms           ARRAY<STRUCT<
        room_id:STRING,
        room_name:STRING,
        viewers:INT,
        gmv:DECIMAL(12,2)
    >>                                  COMMENT 'Top rooms by viewers',
    recent_alerts       ARRAY<STRUCT<
        alert_id:STRING,
        room_id:STRING,
        alert_type:STRING,
        severity:STRING,
        description:STRING,
        detected_at:STRING
    >>                                  COMMENT 'Recent anomaly alerts'
)
COMMENT 'Real-time dashboard snapshot (refreshed every 30s)'
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');
