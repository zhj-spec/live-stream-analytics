"""Kafka reader for real-time dashboard data.

Reads the latest events from Kafka and computes dashboard metrics
without needing Redis or Flink. Uses kafka-python-ng.
"""

import json
import logging
import time
from collections import defaultdict
from threading import Lock
from typing import Optional

logger = logging.getLogger("backend.kafka_reader")

# In-memory real-time metrics (updated by Kafka reader)
_metrics_lock = Lock()
_platform_metrics = {
    "active_rooms": 0,
    "total_viewers": 0,
    "total_enters": 0,
    "total_orders": 0,
    "total_gmv": 0.0,
    "total_comments": 0,
    "positive_comments": 0,
    "negative_comments": 0,
    "rooms": {},  # room_id -> {viewers, orders, gmv, name, ...}
    "last_update": 0,
}


def get_platform_metrics() -> dict:
    """Get the latest platform metrics snapshot."""
    with _metrics_lock:
        metrics = dict(_platform_metrics)
    rooms_list = []
    for rid, rdata in metrics.get("rooms", {}).items():
        rooms_list.append({
            "room_id": rid,
            "room_name": rdata.get("room_name", rid),
            "host_name": rdata.get("host_name", ""),
            "category": rdata.get("category", "general"),
            "viewers": rdata.get("viewers", 0),
            "gmv": rdata.get("gmv", 0),
            "orders": rdata.get("orders", 0),
            "status": "live",
        })
    rooms_list.sort(key=lambda r: r["viewers"], reverse=True)
    return {
        "active_rooms": len([r for r in rooms_list if r["viewers"] > 0]),
        "total_viewers": sum(r["viewers"] for r in rooms_list),
        "today_gmv": round(metrics.get("total_gmv", 0), 2),
        "today_orders": metrics.get("total_orders", 0),
        "avg_conversion": round(metrics["total_orders"] / max(metrics["total_enters"], 1), 4),
        "platform_sentiment": _compute_sentiment(metrics),
        "top_rooms": rooms_list[:5],
        "recent_alerts": [],
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "note": f"Kafka实时数据 (已处理{metrics['total_enters']}条事件)",
        "_raw_enters": metrics["total_enters"],
        "_raw_orders": metrics["total_orders"],
    }


def _compute_sentiment(m: dict) -> float:
    total = m["positive_comments"] + m["negative_comments"]
    if total == 0:
        return 0.0
    return round((m["positive_comments"] - m["negative_comments"]) / total, 3)


def process_event(event: dict) -> None:
    """Process a single Kafka event and update platform metrics."""
    global _platform_metrics
    event_type = event.get("event_type", "")
    room_id = event.get("room_id", "")
    payload = event.get("payload", {})
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except Exception:
            payload = {}

    with _metrics_lock:
        m = _platform_metrics
        m["last_update"] = time.time()

        # Init room if needed
        if room_id not in m["rooms"]:
            m["rooms"][room_id] = {"viewers": 0, "orders": 0, "gmv": 0.0, "comments": 0}

        room = m["rooms"][room_id]

        if event_type == "viewer_enter":
            m["total_enters"] += 1
            room["viewers"] += 1
        elif event_type == "viewer_leave":
            room["viewers"] = max(0, room["viewers"] - 1)
        elif event_type == "room_update":
            # Real Bilibili crawler event - update room with live data
            m["total_enters"] += 1
            room["viewers"] = int(payload.get("viewer_count", 0))
            room["room_name"] = payload.get("title", room_id)
            room["host_name"] = payload.get("host_name", "")
            room["category"] = "general"
        elif event_type == "viewer_delta":
            # Batch viewer change from crawler
            room["viewers"] = int(payload.get("current_viewers", room["viewers"]))
        elif event_type == "order":
            m["total_orders"] += 1
            room["orders"] += 1
            amt = float(payload.get("total_amount", 0))
            m["total_gmv"] += amt
            room["gmv"] += amt
            if payload.get("product_name"):
                room["room_name"] = f"Room {room_id[:8]}"
        elif event_type == "comment":
            m["total_comments"] += 1
            room["comments"] += 1
            text = payload.get("text", "")
            if any(w in text for w in ["好", "棒", "喜欢", "划算", "赞"]):
                m["positive_comments"] += 1
            elif any(w in text for w in ["差", "烂", "贵", "不好", "别买"]):
                m["negative_comments"] += 1
        elif event_type == "room_start":
            room["room_name"] = payload.get("title", f"Room {room_id[:8]}")
            room["host_name"] = payload.get("host_name", "")
            room["category"] = payload.get("category", "general")


class KafkaDashboardReader:
    """Background Kafka consumer that updates in-memory dashboard metrics."""

    def __init__(self, bootstrap_servers: str = "192.168.16.111:9092"):
        self.bootstrap = bootstrap_servers
        self._running = False

    def start_background(self) -> None:
        """Start Kafka consumer in a background thread."""
        import threading
        self._running = True
        t = threading.Thread(target=self._consume_loop, daemon=True)
        t.start()
        logger.info(f"Kafka dashboard reader started ({self.bootstrap})")

    def stop(self) -> None:
        self._running = False

    def _consume_loop(self) -> None:
        """Real-time stream processing (Flink-equivalent in Python).

        Computes: viewer metrics, sales aggregation, sentiment analysis
        from the live_raw_events Kafka topic.
        """
        try:
            from kafka import KafkaConsumer, KafkaProducer
            import json as json_mod

            consumer = KafkaConsumer(
                'live_raw_events',
                bootstrap_servers=self.bootstrap,
                group_id='backend-stream-processor',
                auto_offset_reset='latest',
                enable_auto_commit=True,
                auto_commit_interval_ms=5000,
                value_deserializer=lambda v: json.loads(v.decode('utf-8')) if v else {},
                consumer_timeout_ms=3000,
                max_poll_records=100,
            )

            # Kafka producer for computed metrics
            producer = KafkaProducer(
                bootstrap_servers=self.bootstrap,
                compression_type='snappy',
                value_serializer=lambda v: json_mod.dumps(v, ensure_ascii=False).encode('utf-8'),
            )

            logger.info("Stream processor connected to Kafka")

            # Window state: room_id -> accumulated metrics
            import time as time_mod
            windows = {}
            window_start = time_mod.time()

            for msg in consumer:
                if not self._running:
                    break
                try:
                    event = msg.value
                    process_event(event)  # Update dashboard metrics

                    # Windowed aggregation (10-second tumbling windows)
                    now = time_mod.time()
                    if now - window_start >= 10:
                        # Emit window results
                        for rid, w in windows.items():
                            if w['enters'] > 0 or w['leaves'] > 0:
                                producer.send('live_viewer_metrics', key=rid.encode(), value={
                                    'room_id': rid,
                                    'window_start': window_start,
                                    'window_end': now,
                                    'current_viewers': w['viewers'],
                                    'total_enters': w['enters'],
                                    'total_leaves': w['leaves'],
                                })
                        windows.clear()
                        window_start = now

                    # Update window state
                    rid = event.get('room_id', '')
                    etype = event.get('event_type', '')
                    if rid not in windows:
                        windows[rid] = {'viewers': 0, 'enters': 0, 'leaves': 0}
                    if etype in ('viewer_enter', 'room_update', 'viewer_delta'):
                        windows[rid]['enters'] += 1
                        windows[rid]['viewers'] = max(0, windows[rid]['viewers'] + 1)
                    elif etype == 'viewer_leave':
                        windows[rid]['leaves'] += 1
                        windows[rid]['viewers'] = max(0, windows[rid]['viewers'] - 1)

                except Exception as e:
                    logger.debug(f"Stream processing error: {e}")

            consumer.close()
            producer.close()
        except ImportError:
            logger.warning("kafka-python not available for stream processing")
        except Exception as e:
            logger.error(f"Stream processor error: {e}")

        """Consume events from Kafka and update platform metrics."""
        try:
            from kafka import KafkaConsumer
            consumer = KafkaConsumer(
                'live_raw_events',
                bootstrap_servers=self.bootstrap,
                group_id='dashboard-reader-group',
                auto_offset_reset='earliest',
                enable_auto_commit=True,
                auto_commit_interval_ms=5000,
                value_deserializer=lambda v: json.loads(v.decode('utf-8')) if v else {},
                consumer_timeout_ms=3000,
                max_poll_records=100,
            )
            logger.info("Kafka consumer connected, reading live_raw_events...")
            for msg in consumer:
                if not self._running:
                    break
                try:
                    process_event(msg.value)
                except Exception as e:
                    logger.debug(f"Event processing error: {e}")
            consumer.close()
        except ImportError:
            logger.warning("kafka-python-ng not available")
        except Exception as e:
            logger.error(f"Kafka consumer error: {e}")
