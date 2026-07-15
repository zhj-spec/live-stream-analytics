"""Main entry point for the Live-Streaming E-Commerce Data Simulator.

Orchestrates all generators to produce realistic live-streaming events
at configurable rates. The simulator runs in a tight event loop with
a configurable tick interval, generating events for all active rooms.

Usage:
    python -m simulator.main
    python -m simulator.main --config config.json
    python -m simulator.main --rooms 50 --users 5000 --rate 100
"""

import asyncio
import signal
import sys
import time
import argparse
from pathlib import Path

from simulator.config import SimulatorConfig
from simulator.generators.room_generator import RoomGenerator
from simulator.generators.user_generator import UserGenerator
from simulator.generators.product_generator import ProductGenerator
from simulator.generators.view_events import ViewEventGenerator
from simulator.generators.comment_events import CommentEventGenerator
from simulator.generators.order_events import OrderEventGenerator
from simulator.generators.host_events import HostEventGenerator
from simulator.producers.kafka_producer import KafkaEventProducer
from simulator.producers.batch_writer import BatchWriter
from simulator.utils.logger import setup_logger
from simulator.utils.metrics import MetricsTracker

logger = setup_logger("simulator", level="INFO", json_format=True)


class Simulator:
    """Main simulator orchestrator.

    Responsibilities:
    1. Initialize generators for rooms, users, products
    2. Manage the event loop with configurable tick rate
    3. Coordinate event generation across all active rooms
    4. Dispatch events to Kafka and file writers
    5. Report metrics and health status
    """

    def __init__(self, config: SimulatorConfig):
        self.config = config
        self.metrics = MetricsTracker(window_seconds=60.0)

        # Producers
        self.kafka_producer = KafkaEventProducer(config, self.metrics)
        self.batch_writer = BatchWriter(config, self.metrics)

        # Generators (initialized in setup)
        self.room_generator: RoomGenerator | None = None
        self.user_generator: UserGenerator | None = None
        self.product_generator: ProductGenerator | None = None
        self.view_gen: ViewEventGenerator | None = None
        self.comment_gen: CommentEventGenerator | None = None
        self.order_gen: OrderEventGenerator | None = None
        self.host_gen: HostEventGenerator | None = None

        # State
        self._running = False
        self._start_time: float = 0
        self._tick_count: int = 0
        self._last_metrics_report: float = 0

        # Stats
        self._total_events: int = 0

    async def setup(self) -> None:
        """Initialize all generators and producers."""
        logger.info("Initializing simulator...")

        # Initialize generators
        logger.info(f"Generating {self.config.num_products} products...")
        self.product_generator = ProductGenerator(self.config)
        self.product_generator.generate_products()
        logger.info(f"Generated {len(self.product_generator.products)} products")

        logger.info(f"Generating {self.config.num_users} users...")
        self.user_generator = UserGenerator(self.config)
        self.user_generator.generate_users()
        logger.info(f"Generated {len(self.user_generator.users)} users")

        logger.info(f"Generating {self.config.num_rooms} rooms...")
        self.room_generator = RoomGenerator(self.config)
        self.room_generator.generate_rooms()
        logger.info(f"Generated {len(self.room_generator.rooms)} rooms")

        # Initialize event generators
        self.view_gen = ViewEventGenerator(self.config, self.user_generator)
        self.comment_gen = CommentEventGenerator(
            self.config, self.user_generator, self.product_generator)
        self.order_gen = OrderEventGenerator(
            self.config, self.user_generator, self.product_generator)
        self.host_gen = HostEventGenerator(self.config, self.product_generator)

        # Initialize room schedules
        for room in self.room_generator.rooms.values():
            self.host_gen.initialize_room_schedule(room)

        # Start producers
        await self.kafka_producer.start()
        await self.batch_writer.start()

        logger.info("Simulator initialization complete")

    async def run(self) -> None:
        """Main simulation loop."""
        self._running = True
        self._start_time = time.time()
        self._last_metrics_report = self._start_time

        # Tick interval: 200ms = 5 ticks/second
        tick_interval = 0.2
        logger.info(f"Starting simulation loop (tick={tick_interval}s)")

        while self._running:
            loop_start = time.time()

            try:
                events = await self._tick(loop_start)
                self._total_events += len(events)

                # Distribute events to sinks
                if events:
                    await asyncio.gather(
                        self.kafka_producer.send_batch(events),
                        self.batch_writer.write(events),
                    )

            except Exception as e:
                logger.error(f"Error in simulation tick: {e}", extra={"exception": str(e)})

            self._tick_count += 1

            # Periodic metrics report
            if loop_start - self._last_metrics_report >= self.config.metrics_interval_seconds:
                await self._report_metrics(loop_start)
                self._last_metrics_report = loop_start

            # Check run duration
            if (self.config.run_duration_seconds > 0 and
                    loop_start - self._start_time >= self.config.run_duration_seconds):
                logger.info("Run duration reached, stopping...")
                self._running = False
                break

            # Sleep to maintain tick rate
            elapsed = time.time() - loop_start
            sleep_time = max(0, tick_interval - elapsed)
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)

    async def _tick(self, current_time: float) -> list:
        """Execute one simulation tick, generating events for all active rooms.

        Args:
            current_time: Current unix timestamp.

        Returns:
            List of EventEnvelope events generated this tick.
        """
        all_events: list = []

        for room in self.room_generator.rooms.values():
            # Host events (lifecycle + product showcases)
            host_events = self.host_gen.generate_events(room, current_time)
            all_events.extend(host_events)

            if not room.is_live:
                continue

            # Viewer events (enter/leave)
            viewer_events = self.view_gen.generate_events(room, current_time)
            all_events.extend(viewer_events)

            # Get currently active products for this room
            current_product = self.host_gen.get_current_product(room.room_id)
            active_products = [current_product] if current_product else []
            if room.product_ids:
                # Add a couple random products that are visible
                active_products.extend(
                    pid for pid in room.product_ids[:3]
                    if pid not in active_products
                )

            # Comment events
            comment_events = self.comment_gen.generate_events(
                room, current_time, active_products)
            all_events.extend(comment_events)

            # Order events
            order_events = self.order_gen.generate_events(
                room, current_time, active_products)
            all_events.extend(order_events)

        return all_events

    async def _report_metrics(self, current_time: float) -> None:
        """Log periodic metrics snapshot."""
        active_rooms = len(self.room_generator.get_active_rooms()) if self.room_generator else 0
        active_viewers = self.view_gen.get_total_active_viewers() if self.view_gen else 0
        snapshot = self.metrics.snapshot(active_rooms, active_viewers)

        logger.info(
            "Simulator metrics",
            extra=snapshot.to_dict(),
        )

    async def shutdown(self) -> None:
        """Graceful shutdown: flush buffers, close connections."""
        logger.info("Shutting down simulator...")
        self._running = False

        # Report final metrics
        await self._report_metrics(time.time())

        # Stop producers
        await self.kafka_producer.stop()
        await self.batch_writer.stop()

        logger.info(
            "Simulator shutdown complete",
            extra={
                "total_ticks": self._tick_count,
                "total_events": self._total_events,
                "uptime_seconds": self.metrics.uptime_seconds,
                "events_written_file": self.batch_writer.total_written,
            },
        )


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Live-Streaming E-Commerce Data Simulator",
    )
    parser.add_argument("--config", type=str, default=None,
                        help="Path to JSON config file")
    parser.add_argument("--rooms", type=int, default=50,
                        help="Number of rooms to simulate")
    parser.add_argument("--users", type=int, default=5000,
                        help="Number of users to simulate")
    parser.add_argument("--products", type=int, default=200,
                        help="Number of products")
    parser.add_argument("--rate", type=int, default=100,
                        help="Target events per second (approximate)")
    parser.add_argument("--duration", type=int, default=0,
                        help="Run duration in seconds (0=indefinite)")
    parser.add_argument("--kafka", type=str, default="",
                        help="Kafka broker address (enables Kafka output)")
    parser.add_argument("--no-file", action="store_true",
                        help="Disable file output")
    parser.add_argument("--log-level", type=str, default="INFO",
                        help="Log level (DEBUG, INFO, WARNING, ERROR)")
    return parser.parse_args()


async def main() -> None:
    """Entry point: parse args, create config, run simulator."""
    args = parse_args()

    # Build config
    if args.config:
        config = SimulatorConfig.from_file(args.config)
    else:
        config = SimulatorConfig()

    # Override from CLI
    config.num_rooms = args.rooms
    config.num_users = args.users
    config.num_products = args.products
    config.events_per_second = args.rate
    config.run_duration_seconds = args.duration
    if args.kafka:
        config.kafka_brokers = args.kafka
        config.kafka_enabled = True
    if args.no_file:
        config.file_output_enabled = False
    config.log_level = args.log_level

    # Update logger level
    logger.setLevel(getattr(__import__("logging"), config.log_level.upper()))

    logger.info(
        "Simulator starting",
        extra={
            "config": {
                "rooms": config.num_rooms,
                "users": config.num_users,
                "products": config.num_products,
                "rate": config.events_per_second,
                "kafka_enabled": config.kafka_enabled,
                "file_output": config.file_output_enabled,
            }
        },
    )

    simulator = Simulator(config)

    # Handle signals for graceful shutdown
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda: asyncio.create_task(simulator.shutdown()))
        except NotImplementedError:
            # Windows doesn't support add_signal_handler
            signal.signal(sig, lambda s, f: asyncio.create_task(simulator.shutdown()))

    try:
        await simulator.setup()
        await simulator.run()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        await simulator.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
