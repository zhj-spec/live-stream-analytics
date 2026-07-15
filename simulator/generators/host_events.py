"""Generates host/streamer events including product showcases and room lifecycle."""

import uuid
import random
import time
from datetime import datetime, timezone
from typing import Iterator, Optional

from simulator.models.room import Room, RoomStatus
from simulator.models.product import Product
from simulator.models.event_envelope import EventEnvelope
from simulator.config import SimulatorConfig
from simulator.generators.product_generator import ProductGenerator


class HostEventGenerator:
    """Generates host-side events: product showcases and room lifecycle.

    Host behavior patterns:
    - Rooms cycle through live/idle states
    - Products are showcased in sequence with varying duration
    - Flash sales get special treatment (shorter, more intense)
    - Rooms have natural session lengths
    """

    SHOW_TYPES = ["intro", "detail", "flash_sale", "pin", "trial"]
    SHOW_TYPE_WEIGHTS = [0.25, 0.35, 0.15, 0.15, 0.10]
    SHOW_DURATION = {
        "intro": (10, 30),
        "detail": (30, 120),
        "flash_sale": (5, 20),
        "pin": (60, 300),
        "trial": (20, 60),
    }

    def __init__(self, config: SimulatorConfig,
                 product_generator: ProductGenerator):
        self.config = config
        self.product_generator = product_generator
        # Track next showcase time per room
        self._next_showcase: dict[str, float] = {}
        # Track current showcased product per room
        self._current_product: dict[str, Optional[str]] = {}
        # Room lifecycle
        self._room_schedule: dict[str, dict] = {}  # room_id -> {next_start, next_end, ...}

    def initialize_room_schedule(self, room: Room) -> None:
        """Initialize or update a room's lifecycle schedule."""
        now = time.time()

        # Determine if room should be live now
        should_be_live = random.random() < self.config.rooms_active_ratio

        if should_be_live:
            # Start now
            self._start_room(room, now)
        else:
            # Schedule for later
            delay = random.randint(10, self.config.room_idle_period_max * 60)
            self._room_schedule[room.room_id] = {
                "next_start": now + delay,
                "status": "idle",
            }
            room.status = RoomStatus.SCHEDULED

    def _start_room(self, room: Room, start_time: float) -> EventEnvelope:
        """Start a room's live session."""
        room.status = RoomStatus.LIVE
        room.start_time = datetime.fromtimestamp(start_time, tz=timezone.utc)
        room.current_viewers = 0
        room.peak_viewers = 0
        room.total_enters = 0
        room.total_leaves = 0
        room.total_orders = 0
        room.total_gmv = 0.0
        room.total_comments = 0

        duration = random.randint(
            self.config.room_duration_min,
            self.config.room_duration_max,
        ) * 60
        room.expected_duration_minutes = duration / 60.0

        self._room_schedule[room.room_id] = {
            "next_end": start_time + duration,
            "status": "live",
        }

        # Assign products to room
        num_prods = random.randint(*self.config.products_per_room)
        room.product_ids = [
            p.product_id
            for p in random.sample(
                list(self.product_generator.products.values()),
                min(num_prods, len(self.product_generator.products)),
            )
        ]

        return EventEnvelope.room_start(
            room_id=room.room_id,
            user_id=room.host_id,
            host_id=room.host_id,
            host_name=room.host_name,
            category=room.category.value,
            title=room.title,
            expected_duration=room.expected_duration_minutes,
        )

    def _end_room(self, room: Room, end_time: float) -> EventEnvelope:
        """End a room's live session."""
        room.status = RoomStatus.ENDED
        room.end_time = datetime.fromtimestamp(end_time, tz=timezone.utc)

        total_duration = (
            room.end_time - room.start_time
        ).total_seconds() if room.start_time else 0

        event = EventEnvelope.room_end(
            room_id=room.room_id,
            user_id=room.host_id,
            end_reason="manual",
            total_duration=total_duration,
            peak_viewers=room.peak_viewers,
            total_orders=room.total_orders,
            total_gmv=room.total_gmv,
        )

        # Schedule next session
        idle = random.randint(
            self.config.room_idle_period_min,
            self.config.room_idle_period_max,
        ) * 60
        self._room_schedule[room.room_id] = {
            "next_start": end_time + idle,
            "status": "idle",
        }

        return event

    def generate_events(self, room: Room, current_time: float) -> list[EventEnvelope]:
        """Generate host events for a room at current time.

        Returns lifecycle events (start/end) and product showcase events.
        """
        events: list[EventEnvelope] = []

        if room.room_id not in self._room_schedule:
            self.initialize_room_schedule(room)

        schedule = self._room_schedule.get(room.room_id, {})

        # Check for lifecycle transitions
        if schedule.get("status") == "idle":
            next_start = schedule.get("next_start", 0)
            if current_time >= next_start:
                events.append(self._start_room(room, current_time))
        elif schedule.get("status") == "live":
            next_end = schedule.get("next_end", current_time + 3600)
            if current_time >= next_end:
                events.append(self._end_room(room, current_time))
                return events  # No product events when ending

        # Generate product showcase events for live rooms
        if room.is_live:
            showcase_events = self._generate_showcases(room, current_time)
            events.extend(showcase_events)

        return events

    def _generate_showcases(self, room: Room, current_time: float) -> list[EventEnvelope]:
        """Generate product showcase events."""
        events: list[EventEnvelope] = []

        if not room.product_ids:
            return events

        # Check if it's time for next showcase
        next_time = self._next_showcase.get(room.room_id, 0)
        if current_time < next_time:
            # Still in current showcase
            return events

        # Pick a product to showcase
        product_id = random.choice(room.product_ids)
        product = self.product_generator.get_product(product_id)
        if not product:
            return events

        show_type = random.choices(self.SHOW_TYPES,
                                    weights=self.SHOW_TYPE_WEIGHTS, k=1)[0]
        dur_min, dur_max = self.SHOW_DURATION[show_type]
        duration = random.uniform(dur_min, dur_max)

        # Schedule next showcase
        interval = random.uniform(*self.config.showcase_interval_seconds)
        self._next_showcase[room.room_id] = current_time + duration + interval
        self._current_product[room.room_id] = product_id

        events.append(EventEnvelope.product_show(
            room_id=room.room_id,
            user_id=room.host_id,
            product_id=product.product_id,
            product_name=product.product_name,
            show_type=show_type,
            duration_seconds=duration,
        ))

        product.show_count += 1
        return events

    def get_current_product(self, room_id: str) -> Optional[str]:
        """Get currently showcased product for a room."""
        return self._current_product.get(room_id)

    def get_active_products(self, room_ids: list[str]) -> dict[str, Optional[str]]:
        """Get currently showcased products for multiple rooms."""
        return {rid: self._current_product.get(rid) for rid in room_ids}
