"""Periodic batch writer for simulated HDFS file output.

Writes event data to local disk in a structure that mirrors HDFS layout:
  data/raw/events/dt=YYYY-MM-DD/events_{timestamp}.jsonl
"""

import json
import os
import time
import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from simulator.models.event_envelope import EventEnvelope
from simulator.config import SimulatorConfig
from simulator.utils.metrics import MetricsTracker

logger = logging.getLogger("simulator.batch_writer")


class BatchWriter:
    """Writes event batches to local disk files in HDFS-like directory structure.

    Files are partitioned by date (dt=YYYY-MM-DD) and rotated periodically
    to simulate the write pattern of a real streaming data pipeline.
    """

    def __init__(self, config: SimulatorConfig, metrics: MetricsTracker):
        self.config = config
        self.metrics = metrics
        self._buffer: list[dict] = []
        self._current_file: Optional[object] = None
        self._current_dt: str = ""
        self._current_path: str = ""
        self._file_open_time: float = 0
        self._enabled = config.file_output_enabled
        self._running = False
        self._total_written: int = 0

    async def start(self) -> None:
        """Initialize the batch writer."""
        if not self._enabled:
            logger.info("File output disabled")
            return

        base_dir = Path(self.config.file_output_dir)
        base_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Batch writer initialized, output dir: {base_dir.absolute()}")
        self._running = True

    async def stop(self) -> None:
        """Flush buffer and close current file."""
        self._running = False
        self._flush()
        self._close_file()

    async def write(self, events: list[EventEnvelope]) -> None:
        """Write events to the current batch file.

        Args:
            events: List of EventEnvelope instances to write.
        """
        if not self._enabled or not events:
            return

        self._buffer.extend(e.to_dict() for e in events)

        # Periodic flush
        if len(self._buffer) >= 1000:
            self._flush()

        # Time-based rotation
        if (time.time() - self._file_open_time > self.config.file_rotate_interval_seconds
                and self._current_file):
            self._close_file()
            self._open_file()

    def _flush(self) -> None:
        """Write buffer to file."""
        if not self._buffer:
            return

        if not self._current_file:
            self._open_file()

        try:
            for record in self._buffer:
                self._current_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._current_file.flush()
            count = len(self._buffer)
            self._total_written += count
            self.metrics.record_event(count, "file")
            self._buffer.clear()
        except Exception as e:
            logger.error(f"Batch write error: {e}")
            self.metrics.record_failure(len(self._buffer))

    def _open_file(self) -> None:
        """Open a new batch file for writing."""
        now = datetime.now(timezone.utc)
        dt = now.strftime("%Y-%m-%d")
        timestamp = now.strftime("%H%M%S")
        filename = f"events_{timestamp}_{os.getpid()}.jsonl"

        base_dir = Path(self.config.file_output_dir)
        partition_dir = base_dir / f"dt={dt}"
        partition_dir.mkdir(parents=True, exist_ok=True)

        filepath = partition_dir / filename
        self._current_file = open(filepath, "w", encoding="utf-8")
        self._current_dt = dt
        self._current_path = str(filepath)
        self._file_open_time = time.time()

        logger.debug(f"Opened batch file: {filepath}")

    def _close_file(self) -> None:
        """Close the current batch file."""
        if self._current_file:
            self._current_file.close()
            logger.info(f"Closed batch file: {self._current_path} "
                        f"(total written: {self._total_written:,} events)")
            self._current_file = None

    @property
    def total_written(self) -> int:
        return self._total_written
