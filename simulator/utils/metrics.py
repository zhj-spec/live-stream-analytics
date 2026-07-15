"""Simulator throughput and latency metrics tracker."""

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MetricsSnapshot:
    """A point-in-time snapshot of simulator metrics."""

    timestamp: float
    events_generated: int = 0
    events_sent_kafka: int = 0
    events_written_file: int = 0
    events_failed: int = 0
    kafka_produce_latency_ms: float = 0.0
    events_per_second: float = 0.0
    active_rooms: int = 0
    active_viewers: int = 0

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "events_generated": self.events_generated,
            "events_sent_kafka": self.events_sent_kafka,
            "events_written_file": self.events_written_file,
            "events_failed": self.events_failed,
            "kafka_produce_latency_ms": round(self.kafka_produce_latency_ms, 2),
            "events_per_second": round(self.events_per_second, 1),
            "active_rooms": self.active_rooms,
            "active_viewers": self.active_viewers,
        }


class MetricsTracker:
    """Tracks and computes simulator throughput and latency metrics."""

    def __init__(self, window_seconds: float = 60.0):
        self.window_seconds = window_seconds
        self.events_generated: int = 0
        self.events_sent_kafka: int = 0
        self.events_written_file: int = 0
        self.events_failed: int = 0
        self._recent_events: deque[tuple[float, int]] = deque()
        self._recent_latencies: deque[tuple[float, float]] = deque()
        self.start_time: float = time.time()
        self.last_snapshot_time: float = self.start_time

    def record_event(self, count: int = 1, target: str = "kafka",
                     latency_ms: float = 0.0) -> None:
        """Record one or more events being processed.

        Args:
            count: Number of events.
            target: Destination ("kafka" or "file").
            latency_ms: Produce latency in milliseconds.
        """
        now = time.time()
        self.events_generated += count
        if target == "kafka":
            self.events_sent_kafka += count
        elif target == "file":
            self.events_written_file += count
        self._recent_events.append((now, count))
        if latency_ms > 0:
            self._recent_latencies.append((now, latency_ms))

    def record_failure(self, count: int = 1) -> None:
        self.events_failed += count

    def snapshot(self, active_rooms: int = 0, active_viewers: int = 0) -> MetricsSnapshot:
        """Take a point-in-time metrics snapshot.

        Returns:
            MetricsSnapshot with current rates and counts.
        """
        now = time.time()
        cutoff = now - self.window_seconds

        # Clean up old entries
        while self._recent_events and self._recent_events[0][0] < cutoff:
            self._recent_events.popleft()
        while self._recent_latencies and self._recent_latencies[0][0] < cutoff:
            self._recent_latencies.popleft()

        recent_total = sum(c for _, c in self._recent_events)
        elapsed = now - max(cutoff, self._recent_events[0][0]) if self._recent_events else self.window_seconds
        eps = recent_total / max(elapsed, 0.001)

        avg_latency = 0.0
        if self._recent_latencies:
            avg_latency = sum(l for _, l in self._recent_latencies) / len(self._recent_latencies)

        self.last_snapshot_time = now
        return MetricsSnapshot(
            timestamp=now,
            events_generated=self.events_generated,
            events_sent_kafka=self.events_sent_kafka,
            events_written_file=self.events_written_file,
            events_failed=self.events_failed,
            kafka_produce_latency_ms=avg_latency,
            events_per_second=eps,
            active_rooms=active_rooms,
            active_viewers=active_viewers,
        )

    @property
    def total_events(self) -> int:
        return self.events_generated

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self.start_time
