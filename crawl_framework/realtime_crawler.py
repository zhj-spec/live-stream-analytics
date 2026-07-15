"""Real-time Bilibili crawler → Kafka pipeline.

Polls live Bilibili rooms every N seconds, fetches real viewer counts,
room info, and comments, normalizes into EventEnvelope format,
and writes to Kafka for downstream processing.

Usage:
    python -m crawl_framework.realtime_crawler --rooms 6,24756620,9922197
"""

import json
import time
import uuid
import logging
import threading
from datetime import datetime, timezone
from typing import Optional

import requests

logger = logging.getLogger("realtime_crawler")

# Bilibili API config
BILIBILI_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://live.bilibili.com/",
    "Accept": "application/json, text/plain, */*",
}
ROOM_INFO_API = "https://api.live.bilibili.com/room/v1/Room/get_info"
USER_INFO_API = "https://api.live.bilibili.com/live_user/v1/Master/info"


class BilibiliRoomCrawler:
    """Crawls a single Bilibili live room and produces normalized events."""

    def __init__(self, room_id: str, kafka_producer, topic: str = "live_raw_events"):
        self.room_id = room_id
        self.producer = kafka_producer
        self.topic = topic
        self._last_viewers = 0
        self._initialized = False

    def fetch_and_produce(self) -> Optional[dict]:
        """Fetch room info from Bilibili API and produce Kafka events.

        Returns:
            Room info dict if successful, None otherwise.
        """
        try:
            # Fetch room info
            resp = requests.get(
                ROOM_INFO_API,
                params={"room_id": self.room_id},
                headers=BILIBILI_HEADERS,
                timeout=10,
            )
            if resp.status_code != 200:
                return None

            data = resp.json()
            if data.get("code") != 0:
                logger.warning(f"Room {self.room_id} API error: {data.get('message')}")
                return None

            room = data.get("data", {})

            # Extract fields
            actual_room_id = str(room.get("room_id", self.room_id))
            online = room.get("online", 0)
            live_status = room.get("live_status", 0)
            title = room.get("title", "")
            uid = room.get("uid", 0)
            tags = room.get("tags", "")

            # Fetch host name
            host_name = self._get_host_name(uid)

            # Build room info dict
            info = {
                "room_id": actual_room_id,
                "short_id": self.room_id,
                "title": title,
                "host_name": host_name,
                "host_uid": str(uid),
                "online": online,
                "live_status": live_status,
                "tags": tags.split(",") if tags else [],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            # Produce room_start if first time or was offline
            if not self._initialized and live_status == 1:
                self._produce_event("room_start", actual_room_id, str(uid), {
                    "host_id": str(uid),
                    "host_name": host_name,
                    "title": title,
                    "room_id": actual_room_id,
                })

            # Produce viewer_enter/leave events based on delta
            if live_status == 1:
                delta = online - self._last_viewers
                if delta > 0:
                    # New viewers entered (batch)
                    self._produce_event("viewer_delta", actual_room_id, str(uid), {
                        "current_viewers": online,
                        "previous_viewers": self._last_viewers,
                        "delta": delta,
                    })

                # Produce room_update with full metrics
                self._produce_event("room_update", actual_room_id, str(uid), {
                    "viewer_count": online,
                    "title": title,
                    "host_name": host_name,
                    "tags": info["tags"],
                })

            self._last_viewers = online
            self._initialized = True
            return info

        except requests.RequestException as e:
            logger.error(f"Room {self.room_id} request failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Room {self.room_id} error: {e}")
            return None

    def _get_host_name(self, uid: int) -> str:
        """Fetch host name from Bilibili user API."""
        if not uid:
            return "Unknown"
        try:
            resp = requests.get(
                USER_INFO_API,
                params={"uid": uid},
                headers=BILIBILI_HEADERS,
                timeout=5,
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("code") == 0:
                    return data["data"]["info"]["uname"]
        except Exception:
            pass
        return f"User_{uid}"

    def _produce_event(self, event_type: str, room_id: str,
                        user_id: str, payload: dict) -> None:
        """Send a normalized event to Kafka."""
        event = {
            "event_id": str(uuid.uuid4()),
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "room_id": room_id,
            "user_id": user_id,
            "payload": payload,
            "source": "bilibili_crawler",
            "version": "2.0",
        }
        try:
            self.producer.send(
                self.topic,
                key=room_id.encode("utf-8"),
                value=json.dumps(event, ensure_ascii=False).encode("utf-8"),
            )
        except Exception as e:
            logger.error(f"Kafka send error: {e}")


class RealtimeCrawlerManager:
    """Manages multiple Bilibili room crawlers feeding into Kafka."""

    def __init__(self, room_ids: list[str],
                 kafka_brokers: str = "192.168.16.111:9092",
                 poll_interval: float = 10.0):
        self.room_ids = room_ids
        self.poll_interval = poll_interval
        self._running = False
        self._crawlers: dict[str, BilibiliRoomCrawler] = {}
        self._producer = None
        self._stats = {
            "total_fetches": 0,
            "total_events": 0,
            "errors": 0,
            "rooms_data": {},  # room_id -> latest info
        }

        # Initialize Kafka producer
        try:
            from kafka import KafkaProducer
            self._producer = KafkaProducer(
                bootstrap_servers=kafka_brokers,
                compression_type="snappy",
                linger_ms=5,
                batch_size=32768,
                acks=1,
                retries=2,
            )
            logger.info(f"Kafka producer connected to {kafka_brokers}")
        except ImportError:
            logger.error("kafka-python-ng not installed!")
            raise
        except Exception as e:
            logger.error(f"Kafka connection failed: {e}")
            raise

        # Initialize crawlers
        for rid in room_ids:
            self._crawlers[rid] = BilibiliRoomCrawler(rid, self._producer)

    def start(self) -> None:
        """Start the crawling loop in a background thread."""
        self._running = True
        t = threading.Thread(target=self._run_loop, daemon=True)
        t.start()
        logger.info(f"Crawler manager started: {len(self._crawlers)} rooms, "
                     f"interval={self.poll_interval}s")

    def stop(self) -> None:
        """Stop crawling and flush Kafka."""
        self._running = False
        if self._producer:
            self._producer.flush(timeout=10)
            self._producer.close()
        logger.info("Crawler manager stopped")

    def get_stats(self) -> dict:
        """Get current crawling statistics."""
        return {
            **self._stats,
            "rooms": {
                rid: {
                    "room_id": rid,
                    "title": data.get("title", ""),
                    "host_name": data.get("host_name", ""),
                    "viewers": data.get("online", 0),
                    "status": "live" if data.get("live_status") == 1 else "offline",
                }
                for rid, data in self._stats["rooms_data"].items()
            }
        }

    def _run_loop(self) -> None:
        """Main polling loop."""
        logger.info(f"Crawling loop started for rooms: {self.room_ids}")
        while self._running:
            start = time.time()
            for rid, crawler in self._crawlers.items():
                try:
                    info = crawler.fetch_and_produce()
                    self._stats["total_fetches"] += 1
                    if info:
                        self._stats["rooms_data"][rid] = info
                except Exception as e:
                    self._stats["errors"] += 1
                    logger.error(f"Crawl error for {rid}: {e}")

            elapsed = time.time() - start
            sleep_time = max(0.1, self.poll_interval - elapsed)
            logger.debug(f"Poll cycle done in {elapsed:.1f}s, "
                         f"sleeping {sleep_time:.1f}s")
            time.sleep(sleep_time)


# ===== Main entry point =====
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Real-time Bilibili crawler → Kafka")
    parser.add_argument("--rooms", type=str, default="6,24756620,9922197",
                        help="Comma-separated Bilibili room IDs")
    parser.add_argument("--kafka", type=str,
                        default="192.168.16.111:9092,192.168.16.20:9092,192.168.16.3:9092",
                        help="Kafka bootstrap servers")
    parser.add_argument("--interval", type=float, default=10.0,
                        help="Poll interval in seconds")
    parser.add_argument("--log-level", type=str, default="INFO")
    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    room_ids = [r.strip() for r in args.rooms.split(",") if r.strip()]
    print(f"Starting Bilibili crawler for rooms: {room_ids}")
    print(f"Kafka: {args.kafka}")
    print(f"Poll interval: {args.interval}s")
    print()

    manager = RealtimeCrawlerManager(
        room_ids=room_ids,
        kafka_brokers=args.kafka,
        poll_interval=args.interval,
    )
    manager.start()

    try:
        while True:
            time.sleep(10)
            stats = manager.get_stats()
            rooms = stats.get("rooms", {})
            print(f"\n=== Crawl Stats (fetches: {stats['total_fetches']}, "
                  f"errors: {stats['errors']}) ===")
            for rid, data in rooms.items():
                v = data.get("viewers", 0)
                s = data.get("status", "?")
                name = (data.get("title") or f"Room {rid}")[:35]
                host = (data.get("host_name") or "?")[:15]
                print(f"  [{s:7s}] {rid:>10s} | {v:>10,} viewers | "
                      f"{host:15s} | {name}")
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        manager.stop()
