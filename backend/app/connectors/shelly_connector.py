"""Shelly connector facade — routes to local RPC or Shelly Cloud based on config.

  Local (same LAN):  set SHELLY_DEVICE_1_URL=http://192.168.x.x/rpc
  Cloud (remote):    set SHELLY_CLOUD_SERVER + SHELLY_CLOUD_AUTH_KEY, leave device URLs blank
"""
from __future__ import annotations

import logging
from typing import List

from app.config import get_settings
from app.connectors.base import BaseConnector
from app.schemas import UnifiedEvent
from app.services.event_bus import EventBus

logger = logging.getLogger(__name__)


class ShellyConnector(BaseConnector):
    name = "shelly"
    poll_interval = 15

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(event_bus)
        settings = get_settings()
        self._delegate: BaseConnector

        if settings.shelly_cloud_server and settings.shelly_cloud_auth_key:
            from app.connectors.shelly_cloud_connector import ShellyCloudConnector
            self._delegate = ShellyCloudConnector(event_bus)
            logger.info("Shelly: using Cloud API (%s)", settings.shelly_cloud_server)
        elif settings.shelly_devices:
            from app.connectors.shelly_local_connector import ShellyLocalConnector
            self._delegate = ShellyLocalConnector(event_bus)
            logger.info("Shelly: using local RPC (%d devices)", len(settings.shelly_devices))
        else:
            from app.connectors.shelly_null_connector import ShellyNullConnector
            self._delegate = ShellyNullConnector(event_bus)
            logger.info("Shelly: no credentials configured — disabled")

        self.poll_interval = self._delegate.poll_interval

    async def start(self) -> None:
        await self._delegate.start()

    async def stop(self) -> None:
        await self._delegate.stop()

    async def poll(self) -> List[UnifiedEvent]:
        return await self._delegate.poll()
