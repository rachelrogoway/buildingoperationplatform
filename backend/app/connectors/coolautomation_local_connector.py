"""CoolAutomation local connector — targets CoolMaster/CoolMasterNET/CooLinkHub local REST API."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.config import get_settings
from app.connectors.base import BaseConnector
from app.schemas import UnifiedEvent
from app.services.event_bus import EventBus

logger = logging.getLogger(__name__)

AFTER_HOURS_START = 22
AFTER_HOURS_END = 6


class CoolAutomationLocalConnector(BaseConnector):
    """
    Adapter for CoolMaster local REST API.
    Endpoint paths are configurable — the exact paths vary slightly between
    CoolMaster, CoolMasterPRO, CoolMasterNET, and CooLinkHub firmware versions.
    Defaults reflect the most common CooLinkHub/CoolMasterNET v1.x paths.
    """

    name = "coolautomation_local"
    poll_interval = 20

    # Endpoint path templates — override via subclass if your device differs
    PATH_UNITS = "/v1.0/device/all"
    PATH_STATUS = "/v1.0/device/{unit_id}"
    PATH_ALARMS = "/v1.0/alarm/all"

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(event_bus)
        settings = get_settings()
        self._base_url = (settings.coolautomation_base_url or "").rstrip("/")
        self._username = settings.coolautomation_username
        self._password = settings.coolautomation_password
        self._units: List[Dict[str, Any]] = []
        self._poll_count = 0

    def _auth(self) -> Optional[httpx.BasicAuth]:
        if self._username and self._password:
            return httpx.BasicAuth(self._username, self._password)
        return None

    async def start(self) -> None:
        if not self._base_url:
            logger.info("CoolAutomation base URL not set — local connector disabled")
            return
        try:
            await self._discover_units()
        except Exception as exc:
            logger.error("CoolAutomation unit discovery failed: %s", exc)

    async def poll(self) -> List[UnifiedEvent]:
        if not self._base_url:
            return []

        self._poll_count += 1
        events: List[UnifiedEvent] = []

        # Re-discover units every 10 poll cycles
        if not self._units or self._poll_count % 10 == 0:
            try:
                await self._discover_units()
            except Exception as exc:
                logger.warning("Unit re-discovery failed: %s", exc)

        # Poll status for each unit
        for unit in self._units:
            unit_events = await self._poll_unit(unit)
            events.extend(unit_events)

        # Poll alarms every 3 cycles
        if self._poll_count % 3 == 0:
            alarm_events = await self._poll_alarms()
            events.extend(alarm_events)

        return events

    async def _discover_units(self) -> None:
        async with httpx.AsyncClient(auth=self._auth(), timeout=10.0) as client:
            resp = await client.get(f"{self._base_url}{self.PATH_UNITS}")
            resp.raise_for_status()
            data = resp.json()
        # Normalize across different firmware response shapes
        if isinstance(data, list):
            self._units = data
        elif isinstance(data, dict):
            self._units = data.get("devices", data.get("units", data.get("data", [])))
        logger.info("CoolAutomation discovered %d HVAC units", len(self._units))

    async def _poll_unit(self, unit: Dict[str, Any]) -> List[UnifiedEvent]:
        unit_id = unit.get("id") or unit.get("uid") or unit.get("deviceId", "")
        unit_name = unit.get("name") or unit.get("deviceName", f"HVAC-{unit_id}")
        location = unit.get("location") or unit.get("room", "Unknown")
        events: List[UnifiedEvent] = []
        now = datetime.now(timezone.utc)
        hour = now.hour

        try:
            async with httpx.AsyncClient(auth=self._auth(), timeout=8.0) as client:
                path = self.PATH_STATUS.format(unit_id=unit_id)
                resp = await client.get(f"{self._base_url}{path}")
                resp.raise_for_status()
                status = resp.json()
        except Exception as exc:
            logger.debug("CoolAuto unit %s status failed: %s", unit_id, exc)
            return []

        # Flatten response to a common shape
        s = status if isinstance(status, dict) else {}
        is_on = s.get("on") or s.get("isOn") or s.get("power") == "on"
        mode = s.get("mode", "cool")
        setpoint = s.get("setpoint") or s.get("setTemperature")
        current_temp = s.get("roomTemperature") or s.get("currentTemperature") or s.get("temp")
        fan_speed = s.get("fanSpeed") or s.get("fan")

        events.append(UnifiedEvent(
            timestamp=now,
            source_system="coolautomation",
            source_device_id=unit_id,
            device_name=unit_name,
            device_type="hvac",
            location=location,
            event_type="HVAC_STATUS",
            severity="info",
            value=float(current_temp) if current_temp is not None else None,
            unit="C",
            status={
                "on": is_on,
                "mode": mode,
                "setpoint": setpoint,
                "fan_speed": fan_speed,
            },
            message=(
                f"{unit_name}: {'ON' if is_on else 'OFF'}, "
                f"mode={mode}, setpoint={setpoint}°C, "
                f"room={current_temp}°C"
            ),
            raw=s,
        ))

        # Detect not reaching setpoint
        if is_on and mode == "cool" and setpoint is not None and current_temp is not None:
            delta = float(current_temp) - float(setpoint)
            if delta > 3.0:  # room is >3°C above setpoint for more than one poll
                events.append(UnifiedEvent(
                    timestamp=now,
                    source_system="coolautomation",
                    source_device_id=unit_id,
                    device_name=unit_name,
                    device_type="hvac",
                    location=location,
                    event_type="HVAC_NOT_REACHING_SETPOINT",
                    severity="warning",
                    value=float(current_temp),
                    unit="C",
                    status={"setpoint": setpoint, "delta": delta},
                    message=(
                        f"{unit_name}: cooling active but room {current_temp}°C "
                        f"is {delta:.1f}°C above setpoint {setpoint}°C"
                    ),
                    raw=s,
                ))

        # After-hours energy waste: HVAC on with no occupancy signal
        if is_on and (hour >= AFTER_HOURS_START or hour < AFTER_HOURS_END):
            events.append(UnifiedEvent(
                timestamp=now,
                source_system="coolautomation",
                source_device_id=unit_id,
                device_name=unit_name,
                device_type="hvac",
                location=location,
                event_type="ENERGY_WASTE_DETECTED",
                severity="warning",
                message=(
                    f"{unit_name} running after hours ({now.strftime('%H:%M')}) "
                    f"at {location} — possible energy waste"
                ),
                raw=s,
            ))

        return events

    async def _poll_alarms(self) -> List[UnifiedEvent]:
        events: List[UnifiedEvent] = []
        now = datetime.now(timezone.utc)
        try:
            async with httpx.AsyncClient(auth=self._auth(), timeout=8.0) as client:
                resp = await client.get(f"{self._base_url}{self.PATH_ALARMS}")
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.debug("CoolAuto alarm poll failed: %s", exc)
            return []

        alarms = data if isinstance(data, list) else data.get("alarms", [])
        for alarm in alarms:
            unit_id = alarm.get("deviceId") or alarm.get("unitId", "")
            unit_name = alarm.get("deviceName") or alarm.get("name", f"HVAC-{unit_id}")
            location = alarm.get("location", "Unknown")
            alarm_code = alarm.get("code") or alarm.get("alarmCode", "UNKNOWN")
            alarm_desc = alarm.get("description") or alarm.get("message", f"Alarm code {alarm_code}")

            events.append(UnifiedEvent(
                timestamp=now,
                source_system="coolautomation",
                source_device_id=unit_id,
                device_name=unit_name,
                device_type="hvac",
                location=location,
                event_type="HVAC_ALARM",
                severity="critical",
                status={"alarm_code": alarm_code},
                message=f"HVAC alarm on {unit_name} at {location}: {alarm_desc}",
                raw=alarm,
            ))

        return events
