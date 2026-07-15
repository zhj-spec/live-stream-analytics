"""Hive client for batch historical queries.

Used by analytics endpoints to query ADS layer tables for historical
data: daily reports, rankings, funnels, trends.
"""

import logging
from typing import Any, Optional

from backend.config import HiveSettings, get_settings

logger = logging.getLogger("backend.hive")


class HiveClient:
    """Client for querying Hive ADS tables via HiveServer2.

    Falls back gracefully when Hive is unavailable (returns empty results
    instead of crashing) so the dashboard degrades rather than fails.
    """

    def __init__(self, settings: Optional[HiveSettings] = None):
        self.settings = settings or get_settings().hive
        self._connection: Optional[Any] = None

    async def connect(self) -> bool:
        """Attempt to connect to HiveServer2.

        Returns:
            True if connected, False otherwise.
        """
        try:
            from pyhive import hive
            self._connection = hive.Connection(
                host=self.settings.host,
                port=self.settings.port,
                username=self.settings.username,
                database=self.settings.database,
                auth=self.settings.auth,
            )
            logger.info(f"Connected to Hive at {self.settings.host}:{self.settings.port}")
            return True
        except ImportError:
            logger.warning("pyhive not installed, Hive queries disabled")
            return False
        except Exception as e:
            logger.warning(f"Hive connection failed (degraded mode): {e}")
            return False

    async def disconnect(self) -> None:
        """Close Hive connection."""
        if self._connection:
            self._connection.close()

    async def query(self, sql: str, params: Optional[dict] = None) -> list[dict]:
        """Execute a Hive SQL query and return results as list of dicts.

        Args:
            sql: SQL query string.
            params: Query parameters (not used for Hive queries directly).

        Returns:
            List of result rows as dicts, empty list on error.
        """
        if not self._connection:
            return []

        try:
            cursor = self._connection.cursor()
            cursor.execute(sql)
            columns = [desc[0] for desc in cursor.description] if cursor.description else []

            results = []
            for row in cursor.fetchall():
                results.append(dict(zip(columns, row)))

            cursor.close()
            return results
        except Exception as e:
            logger.error(f"Hive query failed: {e}")
            return []

    async def get_viewer_history(
        self, room_id: str, start: str, end: str, granularity: str = "hour"
    ) -> list[dict]:
        """Query viewer metrics from ADS tables."""
        sql = f"""
            SELECT hour_slot, avg_viewers, peak_viewers, total_enters
            FROM live_dws.dws_room_hourly
            WHERE room_id = '{room_id}'
              AND dt >= '{start[:10]}' AND dt <= '{end[:10]}'
              AND hour_slot >= '{start[:13]}' AND hour_slot <= '{end[:13]}'
            ORDER BY hour_slot
            LIMIT 168
        """
        return await self.query(sql)

    async def get_sales_history(
        self, room_id: str, start: str, end: str, category: str = ""
    ) -> list[dict]:
        """Query sales metrics from ADS tables."""
        where = f"room_id = '{room_id}'"
        if category:
            where += f" AND category = '{category}'"
        sql = f"""
            SELECT dt, gmv, order_count, paying_users, conversion_rate, avg_order_value
            FROM live_dws.dws_room_hourly
            WHERE {where}
              AND dt >= '{start[:10]}' AND dt <= '{end[:10]}'
            ORDER BY hour_slot
            LIMIT 500
        """
        return await self.query(sql)

    async def get_sentiment_history(
        self, room_id: str = "", start: str = "", end: str = ""
    ) -> list[dict]:
        """Query sentiment trends."""
        where = []
        if room_id:
            where.append(f"room_id = '{room_id}'")
        if start:
            where.append(f"dt >= '{start[:10]}'")
        if end:
            where.append(f"dt <= '{end[:10]}'")
        sql = f"""
            SELECT dt, hour_slot, positive_ratio, negative_ratio, neutral_ratio,
                   sentiment_score, total_comments
            FROM live_ads.ads_sentiment_trend
            {'WHERE ' + ' AND '.join(where) if where else ''}
            ORDER BY hour_slot DESC
            LIMIT 168
        """
        return await self.query(sql)

    async def get_hot_products(
        self, dt: str = "", limit: int = 50
    ) -> list[dict]:
        """Query hot products ranking."""
        dt_filter = f"WHERE dt = '{dt}'" if dt else ""
        sql = f"""
            SELECT rank, product_id, product_name, category,
                   sales_volume, gmv, sentiment_score, composite_score, trend
            FROM live_ads.ads_hot_products_ranking
            {dt_filter}
            ORDER BY rank
            LIMIT {limit}
        """
        return await self.query(sql)

    async def get_room_performance(
        self, dt: str = "", limit: int = 50
    ) -> list[dict]:
        """Query room performance scorecard."""
        dt_filter = f"WHERE dt = '{dt}'" if dt else ""
        sql = f"""
            SELECT dt, room_id, room_name, category, host_name,
                   duration_minutes, peak_viewers, avg_viewers,
                   total_gmv, gmv_per_hour, conversion_rate,
                   sentiment_score, performance_score, rank
            FROM live_ads.ads_room_performance
            {dt_filter}
            ORDER BY rank
            LIMIT {limit}
        """
        return await self.query(sql)

    async def get_conversion_funnel(self, dt: str = "") -> list[dict]:
        """Query conversion funnel."""
        dt_filter = f"WHERE dt = '{dt}'" if dt else ""
        sql = f"""
            SELECT dt, step, user_count, step_conversion, overall_conversion
            FROM live_ads.ads_conversion_funnel
            {dt_filter}
            ORDER BY step
        """
        return await self.query(sql)
