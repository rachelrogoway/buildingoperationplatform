"""Abstract base class for all device connectors."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List

from app.schemas import UnifiedEvent
from app.services.event_bus import EventBus

logger = logging.getLogger(__name__)


class BaseConnector(ABC):
    name: str = "base"
    poll_interval: int = 15  # seconds

    def __init__(self, event_bus: EventBus) -> None:
        self.event_bus = event_bus
        self.logger = logging.getLogger(f"connector.{self.name}")

    @abstractmethod
    async def poll(self) -> List[UnifiedEvent]:
        """Poll devices and return normalized events."""
        ...

    async def run_once(self) -> None:
        """Run a single poll cycle and publish events."""
        try:
            events = await self.poll()
            for event in events:
                await self.event_bus.publish_normalized(event)
                self.logger.debug("Published %s from %s", event.event_type, event.device_name)
        except Exception as exc:
            self.logger.error("Poll error in %s: %s", self.name, exc, exc_info=True)

    async def start(self) -> None:
        """Called at startup for connectors that need background setup (MQTT etc.)."""

    async def stop(self) -> None:
        """Called at shutdown."""
