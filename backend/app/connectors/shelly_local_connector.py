"""Shelly local RPC connector — polls devices on the same LAN via HTTP RPC."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.config import ShellyDevice, get_settings
from app.connectors.base import BaseConnector
from app.schemas import UnifiedEvent
from app.services.event_bus import EventBus

logger = logging.getLogger(__name__)

HIGH_POWER_W = 3000
HIGH_TEMP_C = 50


def _build_auth(device: ShellyDevice) -> Optional[httpx.DigestAuth]:
    if device.username and device.password:
        return httpx.DigestAuth(device.username, device.password)
    return None


class ShellyLocalConnector(BaseConnector):
    name = "shelly_local"
    poll_interval = 10

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(event_bus)
        self._settings = get_settings()
        self._devices = self._settings.shelly_devices
        self._prev_status: Dict[str, str] = {}

    async def poll(self) -> List[UnifiedEvent]:
        events: List[UnifiedEvent] = []
        for device in self._devices:
            events.extend(await self._poll_device(device))
        return events

    async def _poll_device(self, device: ShellyDevice) -> List[UnifiedEvent]:
        events: List[UnifiedEvent] = []
        base = device.url.rstrip("/")
        key = base

        try:
            async with httpx.AsyncClient(auth=_build_auth(device), timeout=5.0) as client:
                resp = await client.get(f"{base}/Shelly.GetStatus")
                resp.raise_for_status()
                data: Dict[str, Any] = resp.json()
        except Exception as exc:
            logger.warning("Shelly %s unreachable: %s", device.name, exc)
            if self._prev_status.get(key) != "offline":
                self._prev_status[key] = "offline"
                events.append(self._event(device, "DEVICE_OFFLINE", "critical",
                                          f"{device.name} is offline", raw={"error": str(exc)}))
            return events

        if self._prev_status.get(key) == "offline":
            events.append(self._event(device, "DEVICE_ONLINE", "info",
                                      f"{device.name} is back online", raw=data))
        self._prev_status[key] = "online"

        switch = data.get("switch:0") or data.get("relay:0", {})
        if switch:
            power_w = switch.get("apower") or switch.get("power", 0.0)
            events.append(self._event(device,
                                      "POWER_TOO_HIGH" if float(power_w) > HIGH_POWER_W else "POWER_READING",
                                      "warning" if float(power_w) > HIGH_POWER_W else "info",
                                      f"{device.name}: {power_w:.1f}W",
                                      value=float(power_w), unit="W",
                                      status={"on": switch.get("output", False)}, raw=switch))

        temp_data = data.get("temperature:0") or data.get("tmp", {})
        if temp_data:
            temp_c = temp_data.get("tC") or temp_data.get("value")
            if temp_c is not None:
                events.append(self._event(device,
                                          "TEMPERATURE_TOO_HIGH" if float(temp_c) > HIGH_TEMP_C else "TEMPERATURE_READING",
                                          "warning" if float(temp_c) > HIGH_TEMP_C else "info",
                                          f"{device.name}: {temp_c:.1f}°C",
                                          value=float(temp_c), unit="C", raw=temp_data))
        return events

    def _event(self, device: ShellyDevice, event_type: str, severity: str, message: str,
               value: Optional[float] = None, unit: Optional[str] = None,
               status: Optional[Dict] = None, raw: Optional[Dict] = None) -> UnifiedEvent:
        return UnifiedEvent(
            timestamp=datetime.now(timezone.utc),
            source_system="shelly",
            source_device_id=device.url.rstrip("/"),
            device_name=device.name,
            device_type="meter",
            location=device.location,
            event_type=event_type,
            severity=severity,  # type: ignore[arg-type]
            value=value, unit=unit,
            status=status or {}, message=message, raw=raw or {},
        )
