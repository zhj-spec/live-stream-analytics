-- ============================================================================
-- Hive DWD Layer (Data Warehouse Detail) DDL
-- Cleaned, deduplicated, dimension-joined fact tables
-- ============================================================================

CREATE DATABASE IF NOT EXISTS live_dwd
  COMMENT 'Live Streaming E-Commerce DWD Layer - Detail Data'
  LOCATION '/user/hive/warehouse/live_dwd.db';

USE live_dwd;

-- ----------------------------------------------------------------------------
-- DWD: Viewer Flow (enter/leave deduplicated pairs with user dimensions)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dwd_viewer_flow;
CREATE TABLE dwd_viewer_flow (
    event_id            STRING          COMMENT 'Event UUID',
    room_id             STRING          COMMENT 'Room identifier',
    user_id             STRING          COMMENT 'User identifier',
    action              STRING          COMMENT 'enter | leave',
    event_time          TIMESTAMP       COMMENT 'Event timestamp',
    user_gender         STRING          COMMENT 'User gender',
    user_age_group      STRING          COMMENT 'User age group',
    user_city_tier      STRING          COMMENT 'User city tier',
    room_category       STRING          COMMENT 'Room category',
    session_id          STRING          COMMENT 'Generated watch session ID'
)
COMMENT 'Viewer flow - cleaned enter/leave events with dimensions'
PARTITIONED BY (dt STRING COMMENT 'YYYY-MM-DD')
STORED AS ORC
TBLPROPERTIES (
    'orc.compress' = 'SNAPPY',
    'orc.bloom.filter.columns' = 'room_id,user_id'
);

-- ----------------------------------------------------------------------------
-- DWD: Orders (cleaned, with product and room dimensions)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dwd_orders;
CREATE TABLE dwd_orders (
    order_id            STRING          COMMENT 'Order UUID',
    room_id             STRING          COMMENT 'Room where order was placed',
    user_id             STRING          COMMENT 'User who placed order',
    product_id          STRING          COMMENT 'Product purchased',
    product_name        STRING          COMMENT 'Product name at time of purchase',
    product_category    STRING          COMMENT 'Product category',
    quantity            INT             COMMENT 'Quantity purchased',
    unit_price          DECIMAL(10,2)   COMMENT 'Unit price at time of purchase',
    total_amount        DECIMAL(10,2)   COMMENT 'Total order amount',
    order_time          TIMESTAMP       COMMENT 'Order timestamp',
    user_gender         STRING          COMMENT 'User gender',
    user_age_group      STRING          COMMENT 'User age group',
    user_city_tier      STRING          COMMENT 'User city tier',
    room_category       STRING          COMMENT 'Room category',
    is_first_order      BOOLEAN         COMMENT 'Is user first purchase'
)
COMMENT 'Orders - cleaned fact table with dimensions'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES (
    'orc.compress' = 'SNAPPY',
    'orc.bloom.filter.columns' = 'product_id,room_id,user_id'
);

-- ----------------------------------------------------------------------------
-- DWD: Comments (cleaned, with user and room dimensions)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dwd_comments;
CREATE TABLE dwd_comments (
    comment_id          STRING          COMMENT 'Comment UUID',
    room_id             STRING          COMMENT 'Room identifier',
    user_id             STRING          COMMENT 'User who commented',
    comment_text        STRING          COMMENT 'Comment text content',
    comment_time        TIMESTAMP       COMMENT 'Comment timestamp',
    user_gender         STRING          COMMENT 'User gender',
    user_age_group      STRING          COMMENT 'User age group',
    room_category       STRING          COMMENT 'Room category',
    mentions_product    BOOLEAN         COMMENT 'Whether comment mentions a product',
    product_id          STRING          COMMENT 'Mentioned product ID (if any)'
)
COMMENT 'Comments - cleaned fact table with dimensions'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- DWD: Room Sessions (aggregated per-session summary)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dwd_room_sessions;
CREATE TABLE dwd_room_sessions (
    room_id             STRING          COMMENT 'Room identifier',
    session_id          STRING          COMMENT 'Session UUID',
    host_id             STRING          COMMENT 'Host identifier',
    host_name           STRING          COMMENT 'Host name',
    category            STRING          COMMENT 'Room category',
    start_time          TIMESTAMP       COMMENT 'Session start time',
    end_time            TIMESTAMP       COMMENT 'Session end time',
    duration_minutes    INT             COMMENT 'Session duration in minutes',
    total_visitors      INT             COMMENT 'Unique visitors (entered)',
    peak_viewers        INT             COMMENT 'Peak concurrent viewers',
    total_orders        INT             COMMENT 'Total orders placed',
    total_gmv           DECIMAL(12,2)   COMMENT 'Total GMV in session',
    total_comments      INT             COMMENT 'Total comments',
    avg_viewers         DOUBLE          COMMENT 'Average concurrent viewers',
    status              STRING          COMMENT 'live|ended'
)
COMMENT 'Room sessions - one row per live session'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- ----------------------------------------------------------------------------
-- DWD: Product Showcases
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS dwd_product_shows;
CREATE TABLE dwd_product_shows (
    event_id            STRING          COMMENT 'Event UUID',
    room_id             STRING          COMMENT 'Room identifier',
    host_id             STRING          COMMENT 'Host identifier',
    product_id          STRING          COMMENT 'Product showcased',
    product_name        STRING          COMMENT 'Product name',
    show_type           STRING          COMMENT 'intro|detail|flash_sale|pin|trial',
    show_time           TIMESTAMP       COMMENT 'Showcase start time',
    duration_seconds    DOUBLE          COMMENT 'Showcase duration',
    room_category       STRING          COMMENT 'Room category',
    product_category    STRING          COMMENT 'Product category'
)
COMMENT 'Product showcases - fact table'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');
