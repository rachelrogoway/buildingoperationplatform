"""YoLink connector — OAuth2 token flow + REST polling + optional MQTT."""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.config import get_settings
from app.connectors.base import BaseConnector
from app.schemas import UnifiedEvent
from app.services.event_bus import EventBus

logger = logging.getLogger(__name__)

AFTER_HOURS_START = 22  # 10 PM
AFTER_HOURS_END = 6     # 6 AM
TEMP_HIGH_C = 27.0
TEMP_LOW_C = 10.0
BATTERY_LOW_PCT = 20


class YoLinkAuthService:
    """Manages YoLink OAuth2 token lifecycle."""

    def __init__(self, client_id: str, client_secret: str, server_url: str) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._server_url = server_url.rstrip("/")
        self._token: Optional[str] = None
        self._expires_at: float = 0.0

    async def get_token(self) -> str:
        if self._token and time.time() < self._expires_at - 60:
            return self._token
        await self._refresh()
        return self._token  # type: ignore[return-value]

    async def _refresh(self) -> None:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{self._server_url}/open/yolink/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        self._token = data["access_token"]
        self._expires_at = time.time() + int(data.get("expires_in", 7200))
        logger.info("YoLink token refreshed, expires in %ds", data.get("expires_in", 7200))


class YoLinkConnector(BaseConnector):
    name = "yolink"
    poll_interval = 20

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(event_bus)
        settings = get_settings()
        self._server_url = settings.yolink_server_url.rstrip("/")
        self._client_id = settings.yolink_client_id
        self._client_secret = settings.yolink_client_secret
        self._auth: Optional[YoLinkAuthService] = None
        self._devices: List[Dict[str, Any]] = []
        self._device_locations: Dict[str, str] = {}

        if self._client_id and self._client_secret:
            self._auth = YoLinkAuthService(
                self._client_id, self._client_secret, self._server_url
            )

    async def start(self) -> None:
        if not self._auth:
            logger.info("YoLink credentials not configured — connector disabled")
            return
        try:
            await self._refresh_device_list()
        except Exception as exc:
            logger.error("YoLink start error: %s", exc)

    async def poll(self) -> List[UnifiedEvent]:
        if not self._auth:
            return []
        events: List[UnifiedEvent] = []
        if not self._devices:
            try:
                await self._refresh_device_list()
            except Exception as exc:
                logger.error("YoLink device list refresh failed: %s", exc)
                return []
        for device in self._devices:
            device_events = await self._poll_device(device)
            events.extend(device_events)
        return events

    async def _refresh_device_list(self) -> None:
        token = await self._auth.get_token()
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{self._server_url}/open/yolink/v2/api",
                json={"method": "Home.getDeviceList"},
                headers={"Authorization": f"Bearer {token}"},
            )
            resp.raise_for_status()
            data = resp.json()
        self._devices = data.get("data", {}).get("devices", [])
        logger.info("YoLink discovered %d devices", len(self._devices))

    async def _poll_device(self, device: Dict[str, Any]) -> List[UnifiedEvent]:
        events: List[UnifiedEvent] = []
        device_id = device.get("deviceId", "")
        device_name = device.get("name", device_id)
        device_type_raw = device.get("type", "")
        location = self._device_locations.get(device_id, device.get("parentDeviceId", "Unknown"))

        try:
            token = await self._auth.get_token()  # type: ignore[union-attr]
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    f"{self._server_url}/open/yolink/v2/api",
                    json={
                        "method": "Device.getState",
                        "targetDevice": device_id,
                        "token": device.get("token", ""),
                    },
                    headers={"Authorization": f"Bearer {token}"},
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.debug("YoLink poll %s failed: %s", device_name, exc)
            return []

        state = data.get("data", {}).get("state", {})
        events.extend(self._normalize(device_id, device_name, device_type_raw, location, state))
        return events

    def _normalize(
        self,
        device_id: str,
        device_name: str,
        device_type_raw: str,
        location: str,
        state: Dict[str, Any],
    ) -> List[UnifiedEvent]:
        events: List[UnifiedEvent] = []
        now = datetime.now(timezone.utc)
        hour = now.hour

        dtype_map = {
            "YS7808010A": "sensor",  # THSensor
            "YS7707010A": "sensor",  # LeakSensor
            "YS7901010A": "sensor",  # MotionSensor
            "YS7804010A": "sensor",  # DoorSensor
        }
        device_type = "sensor" if "Sensor" in device_type_raw or "sensor" in device_type_raw.lower() else "hub"

        # Water leak
        if "alarm" in state and state.get("type") in ("LeakSensor", None):
            alarm = state.get("alarm", False)
            if alarm or state.get("state") == "alert":
                events.append(UnifiedEvent(
                    timestamp=now,
                    source_system="yolink",
                    source_device_id=device_id,
                    device_name=device_name,
                    device_type="sensor",
                    location=location,
                    event_type="WATER_LEAK_DETECTED",
                    severity="critical",
                    message=f"Water leak detected — {device_name} at {location}",
                    raw=state,
                ))
                return events

        # Temperature + humidity
        temp = state.get("temperature")
        humidity = state.get("humidity")
        if temp is not None:
            severity = "info"
            event_type = "TEMPERATURE_READING"
            if float(temp) > TEMP_HIGH_C:
                severity = "warning"
                event_type = "TEMPERATURE_TOO_HIGH"
            elif float(temp) < TEMP_LOW_C:
                severity = "warning"
                event_type = "TEMPERATURE_TOO_LOW"

            events.append(UnifiedEvent(
                timestamp=now,
                source_system="yolink",
                source_device_id=device_id,
                device_name=device_name,
                device_type="sensor",
                location=location,
                event_type=event_type,
                severity=severity,  # type: ignore[arg-type]
                value=float(temp),
                unit="C",
                status={"humidity": humidity},
                message=f"{device_name}: {temp}°C" + (f", {humidity}% RH" if humidity else ""),
                raw=state,
            ))

        # Motion sensor
        motion = state.get("state") == "alert" and "motion" in device_type_raw.lower()
        if motion:
            after_hours = hour >= AFTER_HOURS_START or hour < AFTER_HOURS_END
            events.append(UnifiedEvent(
                timestamp=now,
                source_system="yolink",
                source_device_id=device_id,
                device_name=device_name,
                device_type="sensor",
                location=location,
                event_type="MOTION_AFTER_HOURS" if after_hours else "DEVICE_ONLINE",
                severity="critical" if after_hours else "info",
                message=f"Motion detected at {device_name} ({'after hours' if after_hours else 'during business hours'})",
                raw=state,
            ))

        # Door sensor
        if state.get("state") == "open" and "door" in device_type_raw.lower():
            open_duration = state.get("openRemind", 0)  # minutes
            if open_duration > 10:
                events.append(UnifiedEvent(
                    timestamp=now,
                    source_system="yolink",
                    source_device_id=device_id,
                    device_name=device_name,
                    device_type="sensor",
                    location=location,
                    event_type="DOOR_OPEN_TOO_LONG",
                    severity="warning",
                    value=float(open_duration),
                    unit="min",
                    message=f"Door open for {open_duration} minutes — {device_name} at {location}",
                    raw=state,
                ))

        # Battery
        battery = state.get("battery")
        if battery is not None and int(battery) < BATTERY_LOW_PCT:
            events.append(UnifiedEvent(
                timestamp=now,
                source_system="yolink",
                source_device_id=device_id,
                device_name=device_name,
                device_type="sensor",
                location=location,
                event_type="BATTERY_LOW",
                severity="warning",
                value=float(battery),
                unit="%",
                message=f"Low battery {battery}% — {device_name} at {location}",
                raw=state,
            ))

        return events
