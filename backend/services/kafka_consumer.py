"""Background Kafka consumer that feeds real-time data to Redis.

Consumes metric topics (viewer_metrics, sales_metrics, sentiment_metrics,
hot_products, anomaly_alerts) and writes to Redis for fast dashboard reads.
"""

import asyncio
import json
import logging
from typing import Optional

from backend.config import KafkaSettings, get_settings
from backend.services.redis_client import RedisClient

logger = logging.getLogger("backend.kafka_consumer")


class MetricsKafkaConsumer:
    """Background service that consumes Kafka metric topics and caches to Redis.

    Runs as an asyncio background task. On startup, subscribes to:
    - live_viewer_metrics
    - live_sales_metrics
    - live_sentiment_metrics
    - live_hot_products
    - live_anomaly_alerts
    """

    TOPICS = [
        "live_viewer_metrics",
        "live_sales_metrics",
        "live_sentiment_metrics",
        "live_hot_products",
        "live_anomaly_alerts",
    ]

    def __init__(self, redis_client: RedisClient,
                 settings: Optional[KafkaSettings] = None):
        self.redis = redis_client
        self.settings = settings or get_settings().kafka
        self._consumer: Optional[object] = None
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the background Kafka consumer."""
        if self._running:
            return

        try:
            from aiokafka import AIOKafkaConsumer

            self._consumer = AIOKafkaConsumer(
                *self.TOPICS,
                bootstrap_servers=self.settings.brokers,
                group_id=self.settings.consumer_group,
                auto_offset_reset=self.settings.consumer_auto_offset_reset,
                enable_auto_commit=self.settings.consumer_enable_auto_commit,
                max_poll_records=self.settings.consumer_max_poll_records,
                session_timeout_ms=self.settings.consumer_session_timeout_ms,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            )
            await self._consumer.start()
            self._running = True
            self._task = asyncio.create_task(self._consume_loop())
            logger.info(f"Kafka consumer started, subscribed to {self.TOPICS}")
        except ImportError:
            logger.warning("aiokafka not installed, Kafka consumer disabled")
        except Exception as e:
            logger.error(f"Failed to start Kafka consumer: {e}")

    async def stop(self) -> None:
        """Stop the Kafka consumer."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._consumer:
            await self._consumer.stop()
            logger.info("Kafka consumer stopped")

    async def _consume_loop(self) -> None:
        """Main consumption loop."""
        logger.info("Kafka consumer loop started")
        while self._running:
            try:
                async for msg in self._consumer:
                    if not self._running:
                        break
                    await self._process_message(msg.topic, msg.value)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Kafka consumer error: {e}")
                await asyncio.sleep(5)  # Backoff before retry

    async def _process_message(self, topic: str, value: dict) -> None:
        """Route message to appropriate Redis storage based on topic."""
        try:
            room_id = value.get("room_id", "")

            if topic == "live_viewer_metrics":
                await self.redis.set_room_viewers(room_id, value, ttl=30)

            elif topic == "live_sales_metrics":
                await self.redis.set_room_sales(room_id, value, ttl=30)
                # Update running GMV
                gmv = value.get("gmv", 0)
                if gmv > 0:
                    await self.redis.incr_room_gmv(room_id, gmv)

            elif topic == "live_sentiment_metrics":
                await self.redis.set_room_sentiment(room_id, value, ttl=30)

            elif topic == "live_hot_products":
                products = value.get("products", [])
                for p in products:
                    pid = p.get("product_id", "")
                    score = p.get("composite_score", 0)
                    if pid:
                        await self.redis.update_hot_product(pid, score)

            elif topic == "live_anomaly_alerts":
                await self.redis.add_alert(value, ttl=3600)

        except Exception as e:
            logger.error(f"Error processing message from {topic}: {e}")
