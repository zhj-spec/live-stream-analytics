"""Generates realistic order/purchase events for live rooms."""

import uuid
import random
import math
from typing import Iterator, Optional

from simulator.models.room import Room
from simulator.models.user import User
from simulator.models.product import Product
from simulator.models.event_envelope import EventEnvelope
from simulator.config import SimulatorConfig
from simulator.generators.user_generator import UserGenerator
from simulator.generators.product_generator import ProductGenerator


class OrderEventGenerator:
    """Generates purchase order events.

    Order patterns:
    - Rate correlates with viewer count and product showcase timing
    - Spikes during flash sales or limited-time offers
    - Average order value varies by category
    - Some users are "whales" (high purchase propensity)
    - New user vs. returning user mix
    """

    def __init__(self, config: SimulatorConfig, user_generator: UserGenerator,
                 product_generator: ProductGenerator):
        self.config = config
        self.user_generator = user_generator
        self.product_generator = product_generator

    def generate_events(self, room: Room, current_time: float,
                        active_products: list[str] | None = None) -> list[EventEnvelope]:
        """Generate order events for a room.

        Args:
            room: The live room.
            current_time: Current unix timestamp.
            active_products: Currently showcased product IDs (higher conversion rate).

        Returns:
            List of order EventEnvelope events.
        """
        if not room.is_live:
            return []

        events: list[EventEnvelope] = []

        viewer_count = max(room.current_viewers, 1)

        # Base order rate per viewer-hour
        base_rate = random.uniform(*self.config.order_rate_per_viewer_hour)

        # Boost during product showcase
        if active_products:
            base_rate *= random.uniform(1.5, 4.0)

        # Expected orders per second for this room
        orders_per_second = viewer_count * base_rate / 3600.0

        # Determine number of orders this tick (Poisson-like)
        num_orders = 0
        if orders_per_second > 0.01:
            num_orders = max(0, int(random.gauss(orders_per_second, orders_per_second * 0.3)))
        elif random.random() < orders_per_second * 5:  # every 200ms tick
            num_orders = 1

        num_orders = min(num_orders, 20)  # Cap

        for _ in range(num_orders):
            user = self.user_generator.random_user()

            # Check if user has purchase propensity
            if random.random() > user.purchase_propensity * 3:
                continue

            # Select product
            product = self._select_product(room, user, active_products)
            if not product:
                continue

            # Compute order
            quantity = self._random_quantity(product)
            unit_price = product.price
            # Apply "live room discount"
            discount = random.uniform(0.7, 1.0)
            total_amount = round(unit_price * quantity * discount, 2)

            order_id = f"ord_{uuid.uuid4().hex[:16]}"
            is_first = user.total_orders == 0

            events.append(EventEnvelope.order(
                room_id=room.room_id,
                user_id=user.user_id,
                order_id=order_id,
                product_id=product.product_id,
                product_name=product.product_name,
                quantity=quantity,
                unit_price=unit_price,
                total_amount=total_amount,
                is_first_order=is_first,
            ))

            # Update stats
            product.order_count += quantity
            product.total_gmv += total_amount
            user.total_orders += 1
            user.total_spent += total_amount

        room.total_orders += len(events)
        room.total_gmv += sum(
            e.payload.get("total_amount", 0) for e in events
        )

        return events

    def _select_product(self, room: Room, user: User,
                        active_products: list[str] | None) -> Optional[Product]:
        """Select a product for the user to purchase, considering:
        - Currently active/showcased products
        - User's category preferences
        - Room's product catalog
        - Price sensitivity
        """
        candidates = []

        if active_products:
            for pid in active_products:
                p = self.product_generator.get_product(pid)
                if p:
                    candidates.append(p)

        if not candidates and room.product_ids:
            for pid in random.sample(room.product_ids, min(5, len(room.product_ids))):
                p = self.product_generator.get_product(pid)
                if p:
                    candidates.append(p)

        if not candidates:
            p = self.product_generator.random_product()
            if p:
                candidates.append(p)

        if not candidates:
            return None

        # Filter by price sensitivity
        affordable = [p for p in candidates
                      if p.price <= user.total_spent * 2 or random.random() < 0.3]
        if not affordable:
            affordable = candidates

        return random.choice(affordable)

    @staticmethod
    def _random_quantity(product: Product) -> int:
        """Quantity distribution: mostly 1, some 2-5, rarely more."""
        roll = random.random()
        if roll < 0.65:
            return 1
        elif roll < 0.85:
            return 2
        elif roll < 0.95:
            return random.randint(3, 5)
        else:
            return random.randint(6, 20)
