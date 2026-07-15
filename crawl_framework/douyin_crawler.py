"""Real-time Douyin (抖音) live commerce crawler → Kafka.

Polls Douyin live rooms for real viewer counts, product lists,
and room metadata. Normalizes into EventEnvelope for Kafka streaming.

Usage:
    python -m crawl_framework.douyin_crawler --rooms 646454278948 --kafka 192.168.16.111:9092 --interval 8
"""

import json
import time
import uuid
import logging
import threading
import re
from datetime import datetime, timezone
from typing import Optional

import requests

logger = logging.getLogger("douyin_crawler")

DOUYIN_HEADERS_TEMPLATE = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://live.douyin.com/",
    "Accept": "application/json, text/plain, */*",
}


class DouyinRoomCrawler:
    """Crawls a single Douyin live room and produces events to Kafka."""

    def __init__(self, room_id: str, cookie: str,
                 kafka_producer, topic: str = "live_raw_events"):
        self.room_id = room_id
        self.cookie = cookie
        self.producer = kafka_producer
        self.topic = topic
        self._last_viewers = 0
        self._last_products = []

    def fetch_and_produce(self) -> Optional[dict]:
        """Fetch room info from Douyin API and produce Kafka events.

        Returns room info dict with: room_id, title, host_name, viewers,
        products list (if available), status.
        """
        try:
            headers = {**DOUYIN_HEADERS_TEMPLATE, "Cookie": self.cookie}
            url = (f"https://live.douyin.com/webcast/room/web/enter/"
                   f"?web_rid={self.room_id}&aid=6383&live_id=1")
            resp = requests.get(url, headers=headers, timeout=10)

            if resp.status_code != 200:
                return None
            data = resp.json()

            if data.get("status_code") != 0:
                logger.warning(f"Douyin room {self.room_id}: {data.get('status_msg')}")
                return None

            # Parse room data (Douyin nests it in data.data[0])
            inner = data.get("data", {})
            room_list = inner.get("data", [])
            if not room_list:
                return None

            room = room_list[0]
            title = room.get("title", "")
            rid = room.get("id_str", self.room_id)
            viewers_str = room.get("user_count_str", "0")
            viewers = self._parse_viewers(viewers_str)
            status = int(room.get("status", 0))
            cover = room.get("cover", {}).get("url_list", [""])[0] if room.get("cover") else ""

            # Fetch product/shopping data
            products = self._fetch_products(rid, headers)
            if products:
                self._last_products = products

            # Build room info
            info = {
                "room_id": rid,
                "short_id": self.room_id,
                "title": title,
                "viewers_str": viewers_str,
                "viewers": viewers,
                "live_status": status,
                "cover": cover,
                "products": self._last_products,
                "product_count": len(self._last_products),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            # Produce room_update event to Kafka
            self._produce_event("room_update", rid, "", {
                "viewer_count": viewers,
                "viewer_str": viewers_str,
                "title": title,
                "host_name": "",
                "product_count": info["product_count"],
                "products": self._last_products[:5] if self._last_products else [],
            })

            # Produce viewer delta event
            delta = viewers - self._last_viewers
            if delta != 0:
                self._produce_event("viewer_delta", rid, "", {
                    "current_viewers": viewers,
                    "previous_viewers": self._last_viewers,
                    "delta": delta,
                    "platform": "douyin",
                })

            self._last_viewers = viewers
            return info

        except requests.RequestException as e:
            logger.error(f"Douyin room {self.room_id} request: {e}")
            return None
        except Exception as e:
            logger.error(f"Douyin room {self.room_id}: {e}")
            return None

    def _parse_viewers(self, vstr: str) -> int:
        """Parse Douyin viewer string: '3w+' → 30000, '1.2w' → 12000"""
        if not vstr:
            return 0
        vstr = vstr.replace("+", "").strip()
        if "w" in vstr:
            return int(float(vstr.replace("w", "")) * 10000)
        try:
            return int(vstr)
        except ValueError:
            return 0

    def _fetch_products(self, room_id: str, headers: dict) -> list[dict]:
        """Try to fetch product/shopping cart data for the room."""
        try:
            # Douyin shopping API
            url = (f"https://live.douyin.com/webcast/room/web/shop/"
                   f"?room_id={room_id}&aid=6383&live_id=1")
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code == 200:
                data = resp.json()
                products = data.get("data", {}).get("products", [])
                return [
                    {
                        "product_id": p.get("product_id", p.get("id", "")),
                        "name": p.get("title", p.get("name", "")),
                        "price": float(p.get("price", 0)),
                        "sales": int(p.get("sales", p.get("sold_num", 0))),
                        "image": p.get("cover", p.get("img", "")),
                    }
                    for p in (products or [])
                ]
        except Exception:
            pass
        return []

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
            "source": "douyin_crawler",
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


class DouyinCrawlerManager:
    """Manages multiple Douyin room crawlers feeding into Kafka."""

    def __init__(self, room_ids: list[str], cookie: str,
                 kafka_brokers: str = "192.168.16.111:9092",
                 poll_interval: float = 10.0):
        self.room_ids = room_ids
        self.cookie = cookie
        self.poll_interval = poll_interval
        self._running = False
        self._crawlers: dict[str, DouyinRoomCrawler] = {}
        self._stats = {"total_fetches": 0, "errors": 0, "rooms_data": {}}

        try:
            from kafka import KafkaProducer
            self._producer = KafkaProducer(
                bootstrap_servers=kafka_brokers,
                compression_type="snappy",
                linger_ms=5,
                batch_size=32768,
                acks=1,
            )
            logger.info(f"Kafka connected: {kafka_brokers}")
        except Exception as e:
            logger.error(f"Kafka failed: {e}")
            raise

        for rid in room_ids:
            self._crawlers[rid] = DouyinRoomCrawler(
                rid, cookie, self._producer)

    def start(self) -> None:
        self._running = True
        t = threading.Thread(target=self._run_loop, daemon=True)
        t.start()
        logger.info(f"Douyin crawler: {len(self._crawlers)} rooms, "
                     f"interval={self.poll_interval}s")

    def stop(self) -> None:
        self._running = False
        if self._producer:
            self._producer.flush(timeout=10)
            self._producer.close()

    def get_stats(self) -> dict:
        return {
            **self._stats,
            "rooms": {
                rid: {
                    "room_id": rid,
                    "title": data.get("title", ""),
                    "viewers": data.get("viewers", 0),
                    "viewers_str": data.get("viewers_str", "0"),
                    "products": data.get("product_count", 0),
                }
                for rid, data in self._stats["rooms_data"].items()
            }
        }

    def _run_loop(self) -> None:
        logger.info(f"Douyin crawl loop for: {self.room_ids}")
        while self._running:
            for rid, crawler in self._crawlers.items():
                try:
                    info = crawler.fetch_and_produce()
                    self._stats["total_fetches"] += 1
                    if info:
                        self._stats["rooms_data"][rid] = info
                except Exception as e:
                    self._stats["errors"] += 1
                    logger.error(f"Crawl error {rid}: {e}")
            time.sleep(self.poll_interval)


# ===== CLI Entry =====
if __name__ == "__main__":
    import argparse, os

    parser = argparse.ArgumentParser(description="Douyin Live Crawler → Kafka")
    parser.add_argument("--rooms", type=str, required=True,
                        help="Comma-separated Douyin room IDs")
    parser.add_argument("--cookie", type=str, default=os.environ.get("DOUYIN_COOKIE", ""),
                        help="Douyin cookie string (or set DOUYIN_COOKIE env)")
    parser.add_argument("--kafka", type=str,
                        default="192.168.16.111:9092,192.168.16.20:9092,192.168.16.3:9092")
    parser.add_argument("--interval", type=float, default=10.0)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    room_ids = [r.strip() for r in args.rooms.split(",") if r.strip()]
    print(f"Douyin Live Crawler: {room_ids}")
    print(f"Kafka: {args.kafka}")

    mgr = DouyinCrawlerManager(room_ids, args.cookie, args.kafka, args.interval)
    mgr.start()

    try:
        while True:
            time.sleep(10)
            stats = mgr.get_stats()
            rooms = stats.get("rooms", {})
            print(f"\n=== Douyin Live (fetches: {stats['total_fetches']}) ===")
            for rid, d in rooms.items():
                print(f"  Room {rid}: {d['viewers_str']} ({d['viewers']:,}) | "
                      f"Products: {d['products']} | {d.get('title','?')[:30]}")
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        mgr.stop()
