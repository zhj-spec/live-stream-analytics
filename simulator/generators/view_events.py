"""Generates realistic viewer enter/leave events with surge and wane patterns."""

import uuid
import math
import random
import time
from typing import Iterator, Optional

from simulator.models.room import Room
from simulator.models.user import User
from simulator.models.event_envelope import EventEnvelope
from simulator.config import SimulatorConfig
from simulator.generators.user_generator import UserGenerator


class ViewEventGenerator:
    """Generates viewer enter and leave events for live rooms.

    Simulates realistic viewer patterns:
    - Base viewer count varies by room popularity and time of day
    - Periodic surges (flash sales, host promotion) cause spikes
    - Natural wane as room ages
    - Viewer count follows a sine wave + random walk pattern
    """

    ENTER_SOURCES = ["feed", "search", "follow", "share", "recommend"]
    SOURCE_WEIGHTS = [0.40, 0.15, 0.25, 0.10, 0.10]
    LEAVE_REASONS = ["manual", "timeout", "app_background", "connection_lost"]
    LEAVE_WEIGHTS = [0.70, 0.15, 0.10, 0.05]

    def __init__(self, config: SimulatorConfig, user_generator: UserGenerator):
        self.config = config
        self.user_generator = user_generator
        # Track per-room viewer sets and watch start times
        self._room_viewers: dict[str, dict[str, float]] = {}  # room_id -> {user_id: enter_time}
        # Surge state per room
        self._room_surge: dict[str, tuple[float, float]] = {}  # room_id -> (surge_end, multiplier)

    def generate_events(self, room: Room, current_time: float) -> list[EventEnvelope]:
        """Generate viewer enter/leave events for a room at a given time.

        Args:
            room: The live room to generate events for.
            current_time: Current unix timestamp.

        Returns:
            List of EventEnvelope events to publish.
        """
        events: list[EventEnvelope] = []

        if not room.is_live:
            return events

        viewers = self._room_viewers.setdefault(room.room_id, {})

        # --- Compute target viewer count ---
        base = max(50, room.avg_viewers_historical)
        target = self._compute_target_viewers(room, current_time, base)

        current_count = len(viewers)

        # --- Handle surges ---
        surge_mult = 1.0
        if room.room_id in self._room_surge:
            surge_end, mult = self._room_surge[room.room_id]
            if current_time < surge_end:
                surge_mult = mult
            else:
                del self._room_surge[room.room_id]
        elif random.random() < self.config.viewer_surge_probability / 60.0:
            # Start a new surge
            mult = random.uniform(*self.config.viewer_surge_multiplier)
            duration = random.uniform(30, 180)  # 30s to 3min surge
            self._room_surge[room.room_id] = (current_time + duration, mult)

        target = int(target * surge_mult)

        # --- Generate enters and leaves ---
        delta = target - current_count

        # Enters
        if delta > 0:
            enter_count = max(1, int(delta * random.uniform(0.05, 0.15)))
            enter_count = min(enter_count, delta)
            for _ in range(enter_count):
                user = self.user_generator.random_user()
                if user.user_id not in viewers:
                    viewers[user.user_id] = current_time
                    events.append(EventEnvelope.viewer_enter(
                        room_id=room.room_id,
                        user_id=user.user_id,
                        enter_source=random.choices(
                            self.ENTER_SOURCES, weights=self.SOURCE_WEIGHTS, k=1)[0],
                        device=random.choice(["ios", "android", "web"]),
                    ))

        # Leaves (natural + timeouts)
        leave_rate = random.uniform(*self.config.viewer_leave_rate)
        expected_leaves = int(current_count * leave_rate)
        # Also check for users exceeding their watch time
        timeout_users = []
        for uid, enter_time in list(viewers.items()):
            user = self.user_generator.get_user(uid)
            if user and current_time - enter_time > user.watch_time_mean_seconds:
                timeout_users.append(uid)

        leave_candidates = min(expected_leaves + len(timeout_users), current_count)
        if leave_candidates > 0 and viewers:
            leaves = min(leave_candidates, len(viewers))
            leaving = random.sample(list(viewers.keys()), leaves)
            for uid in leaving:
                watch_duration = current_time - viewers.pop(uid, current_time)
                events.append(EventEnvelope.viewer_leave(
                    room_id=room.room_id,
                    user_id=uid,
                    watch_duration=round(watch_duration, 1),
                    leave_reason=random.choices(
                        self.LEAVE_REASONS, weights=self.LEAVE_WEIGHTS, k=1)[0],
                ))

        # Update room stats
        room.current_viewers = len(viewers)
        room.peak_viewers = max(room.peak_viewers, len(viewers))
        enters = sum(1 for e in events if e.event_type.value == "viewer_enter")
        leaves = sum(1 for e in events if e.event_type.value == "viewer_leave")
        room.total_enters += enters
        room.total_leaves += leaves

        return events

    def _compute_target_viewers(self, room: Room, current_time: float,
                                 base: int) -> int:
        """Compute target viewer count using a sine wave + random walk model.

        Viewership follows a pattern:
        - Ramps up in first 5-10 minutes
        - Maintains for middle portion
        - Wanes in last 10-15 minutes
        - Superimposed sine wave for periodic oscillation
        """
        elapsed = current_time - (room.start_time.timestamp() if room.start_time else current_time)
        duration = room.expected_duration_minutes * 60

        # Ramp up in first 15% of stream
        ramp_ratio = min(1.0, elapsed / (duration * 0.15))

        # Decay in last 20% of stream
        if elapsed > duration * 0.8:
            decay = (elapsed - duration * 0.8) / (duration * 0.2)
            ramp_ratio *= (1.0 - decay * 0.3)

        # Sine wave oscillation (±15%) with period ~30 minutes
        sine = math.sin(elapsed / 1800 * 2 * math.pi) * 0.15

        # Random walk noise
        noise = random.gauss(0, 0.05)

        ratio = max(0.3, ramp_ratio + sine + noise)

        return int(base * ratio)

    def end_room(self, room: Room) -> list[EventEnvelope]:
        """Generate leave events for all remaining viewers when a room ends."""
        events: list[EventEnvelope] = []
        viewers = self._room_viewers.pop(room.room_id, {})
        current_time = time.time()
        for uid, enter_time in viewers.items():
            events.append(EventEnvelope.viewer_leave(
                room_id=room.room_id,
                user_id=uid,
                watch_duration=round(current_time - enter_time, 1),
                leave_reason="timeout",
            ))
        return events

    def get_active_viewers(self, room_id: str) -> int:
        """Get current viewer count for a room."""
        return len(self._room_viewers.get(room_id, {}))

    def get_total_active_viewers(self) -> int:
        """Get total active viewers across all rooms."""
        return sum(len(v) for v in self._room_viewers.values())
