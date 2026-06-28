"""CoolAutomation connector facade — selects local (CoolMaster LAN) or cloud (CoolRemote) based on COOLAUTOMATION_MODE."""
from __future__ import annotations

import logging
from typing import List

from app.config import get_settings
from app.connectors.base import BaseConnector
from app.schemas import UnifiedEvent
from app.services.event_bus import EventBus

logger = logging.getLogger(__name__)


class CoolAutomationConnector(BaseConnector):
    name = "coolautomation"
    poll_interval = 25

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(event_bus)
        settings = get_settings()
        mode = settings.coolautomation_mode.lower()

        if mode == "cloud":
            from app.connectors.coolautomation_cloud_connector import CoolAutomationCloudConnector
            self._delegate = CoolAutomationCloudConnector(event_bus)
            logger.info("CoolAutomation: using CoolRemote cloud API")
        else:
            from app.connectors.coolautomation_local_connector import CoolAutomationLocalConnector
            self._delegate = CoolAutomationLocalConnector(event_bus)
            logger.info("CoolAutomation: using local REST API")

        self.poll_interval = self._delegate.poll_interval

    async def start(self) -> None:
        await self._delegate.start()

    async def stop(self) -> None:
        await self._delegate.stop()

    async def poll(self) -> List[UnifiedEvent]:
        return await self._delegate.poll()
