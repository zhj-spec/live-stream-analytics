"""Kafka producer using kafka-python-ng for high-throughput event publishing."""

import asyncio
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from simulator.models.event_envelope import EventEnvelope
from simulator.config import SimulatorConfig
from simulator.utils.metrics import MetricsTracker

logger = logging.getLogger("simulator.kafka_producer")


class KafkaEventProducer:
    """Kafka producer using kafka-python-ng with thread-pool for async compatibility.

    Sends EventEnvelope instances to Kafka topics with:
    - Batching for throughput
    - Thread-based async (avoids aiokafka dependency)
    - Graceful shutdown with flush
    """

    def __init__(self, config: SimulatorConfig, metrics: MetricsTracker):
        self.config = config
        self.metrics = metrics
        self._producer: Optional[object] = None
        self._batch: list[tuple[str, str, str]] = []
        self._last_flush = time.time()
        self._running = False
        self._enabled = config.kafka_enabled
        self._executor = ThreadPoolExecutor(max_workers=2)

    async def start(self) -> None:
        if not self._enabled:
            logger.info("Kafka producer disabled")
            return

        try:
            from kafka import KafkaProducer
            self._producer = KafkaProducer(
                bootstrap_servers=self.config.kafka_brokers,
                compression_type="snappy",
                linger_ms=self.config.kafka_linger_ms,
                batch_size=32768,
                max_request_size=1048576,
                acks=1,
                retries=3,
            )
            self._running = True
            logger.info(f"Kafka producer connected to {self.config.kafka_brokers}")
        except ImportError:
            logger.warning("kafka-python-ng not installed, Kafka producer disabled")
            self._enabled = False
        except Exception as e:
            logger.error(f"Failed to connect Kafka producer: {e}")
            self._enabled = False

    async def stop(self) -> None:
        self._running = False
        await self._flush()
        if self._producer:
            try:
                self._producer.flush(timeout=10)
                self._producer.close()
                logger.info("Kafka producer stopped")
            except Exception as e:
                logger.error(f"Error stopping Kafka producer: {e}")

    async def send(self, event: EventEnvelope, topic: str = "live_raw_events") -> None:
        if not self._enabled or not self._producer:
            return
        start = time.time()
        try:
            value = event.to_dict()
            self._batch.append((topic, event.room_id, json.dumps(value, ensure_ascii=False)))
            if len(self._batch) >= self.config.kafka_batch_size:
                await self._flush()
        except Exception as e:
            logger.error(f"Send error: {e}")
            self.metrics.record_failure(1)

    async def send_batch(self, events: list[EventEnvelope],
                         topic: str = "live_raw_events") -> None:
        if not self._enabled or not self._producer or not events:
            return

        for event in events:
            value = event.to_dict()
            self._batch.append((topic, event.room_id, json.dumps(value, ensure_ascii=False)))

        if len(self._batch) >= self.config.kafka_batch_size:
            await self._flush()

    async def _flush(self) -> None:
        if not self._batch or not self._producer:
            return
        batch = self._batch[:]
        self._batch.clear()

        count = len(batch)
        start = time.time()

        def send_batch():
            success = 0
            for topic, key, value in batch:
                try:
                    kb = key.encode("utf-8") if isinstance(key, str) else (key if isinstance(key, bytes) else None)
                    vb = value.encode("utf-8") if isinstance(value, str) else value
                    self._producer.send(topic, key=kb, value=vb)
                    success += 1
                except Exception as e:
                    logger.error(f"Kafka send error: {e}")
            self._producer.flush(timeout=5)
            return success

        try:
            loop = asyncio.get_event_loop()
            success = await loop.run_in_executor(self._executor, send_batch)
            latency = (time.time() - start) * 1000 / max(count, 1)
            self.metrics.record_event(success, "kafka", latency)
        except Exception as e:
            logger.error(f"Flush error: {e}")
            self.metrics.record_failure(count)
