"""No-op connector used when Shelly is not configured."""
from __future__ import annotations
from typing import List
from app.connectors.base import BaseConnector
from app.schemas import UnifiedEvent


class ShellyNullConnector(BaseConnector):
    name = "shelly_null"
    poll_interval = 60

    async def poll(self) -> List[UnifiedEvent]:
        return []
