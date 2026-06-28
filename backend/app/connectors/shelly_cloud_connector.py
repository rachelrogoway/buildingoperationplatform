"""Shelly Cloud connector — polls the Shelly Cloud REST API for all registered devices.

Setup:
  1. Log in to home.shelly.cloud
  2. Settings → User Settings → Authorization cloud key  → copy it → SHELLY_CLOUD_AUTH_KEY
  3. Note your cloud server shown there (e.g. shelly-13-eu.shelly.cloud) → SHELLY_CLOUD_SERVER

API reference:
  GET  https://{server}/device/all?auth_key={key}
  POST https://{server}/device/status   body: id={device_id}&auth_key={key}
"""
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

HIGH_POWER_W = 3000


class ShellyCloudConnector(BaseConnector):
    name = "shelly"
    poll_interval = 15

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(event_bus)
        settings = get_settings()
        self._server = (settings.shelly_cloud_server or "").strip().rstrip("/")
        self._auth_key = (settings.shelly_cloud_auth_key or "").strip()
        self._devices: Dict[str, Any] = {}   # device_id → last full snapshot
        self._prev_online: Dict[str, bool] = {}

    @property
    def _enabled(self) -> bool:
        return bool(self._server and self._auth_key)

    async def start(self) -> None:
        if not self._enabled:
            self.logger.info("Shelly Cloud not configured — connector disabled")
            return
        try:
            await self._refresh_devices()
        except Exception as exc:
            self.logger.error("Shelly Cloud initial discovery failed: %s", exc)

    async def poll(self) -> List[UnifiedEvent]:
        if not self._enabled:
            return []
        try:
            await self._refresh_devices()
        except Exception as exc:
            self.logger.warning("Shelly Cloud refresh failed: %s", exc)
            return []
        return self._build_events()

    async def _refresh_devices(self) -> None:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://{self._server}/device/all",
                params={"auth_key": self._auth_key},
            )
            resp.raise_for_status()
            body = resp.json()

        if not body.get("isok"):
            raise RuntimeError(f"Shelly Cloud error: {body.get('errors') or body}")

        # devices_status is a dict keyed by device_id
        self._devices = body.get("data", {}).get("devices_status", {})
        self.logger.debug("Shelly Cloud: %d devices loaded", len(self._devices))

    def _build_events(self) -> List[UnifiedEvent]:
        events: List[UnifiedEvent] = []
        now = datetime.now(timezone.utc)

        for device_id, dev in self._devices.items():
            online = dev.get("online", False)
            name = dev.get("name") or dev.get("id", device_id)
            # Location: stored in Shelly Cloud device 'room' field or tags
            location = dev.get("room_id") or dev.get("location") or "Unknown"

            # Online/offline transitions
            was_online = self._prev_online.get(device_id)
            if was_online is not None and was_online != online:
                events.append(self._make_event(
                    device_id=device_id, name=name, location=location,
                    event_type="DEVICE_ONLINE" if online else "DEVICE_OFFLINE",
                    severity="info" if online else "critical",
                    message=f"{name} came {'online' if online else 'offline'}",
                    now=now,
                ))
            self._prev_online[device_id] = online

            if not online:
                continue

            # ── Shelly energy meters (SHEM, EM, EM3) ─────────────────────────
            emeters = dev.get("emeters") or []
            for idx, em in enumerate(emeters):
                power = em.get("power", 0.0)
                events.append(self._make_event(
                    device_id=device_id, name=name, location=location,
                    event_type="POWER_TOO_HIGH" if power > HIGH_POWER_W else "POWER_READING",
                    severity="warning" if power > HIGH_POWER_W else "info",
                    value=round(float(power), 1), unit="W",
                    status={"channel": idx, "total_kwh": em.get("total", 0)},
                    message=f"{name} ch{idx}: {power:.1f}W",
                    now=now,
                ))

            # ── Shelly switches / plugs with power metering (SHSW-PM, SHPLG) ─
            meters = dev.get("meters") or []
            for idx, m in enumerate(meters):
                power = m.get("power", 0.0)
                on = (dev.get("relays") or [{}])[idx].get("ison", False) if dev.get("relays") else False
                events.append(self._make_event(
                    device_id=device_id, name=name, location=location,
                    event_type="POWER_TOO_HIGH" if power > HIGH_POWER_W else "POWER_READING",
                    severity="warning" if power > HIGH_POWER_W else "info",
                    value=round(float(power), 1), unit="W",
                    status={"on": on, "channel": idx},
                    message=f"{name}: {power:.1f}W ({'on' if on else 'off'})",
                    now=now,
                ))

            # ── Device temperature (overheating guard) ────────────────────────
            dev_temp = dev.get("temperature") or dev.get("tmp", {}).get("tC")
            if dev_temp is not None and float(dev_temp) > 50:
                events.append(self._make_event(
                    device_id=device_id, name=name, location=location,
                    event_type="TEMPERATURE_TOO_HIGH",
                    severity="warning",
                    value=round(float(dev_temp), 1), unit="C",
                    message=f"{name} device temp {dev_temp:.1f}°C — overheating risk",
                    now=now,
                ))

        return events

    def _make_event(
        self,
        device_id: str,
        name: str,
        location: str,
        event_type: str,
        severity: str,
        message: str,
        now: datetime,
        value: Optional[float] = None,
        unit: Optional[str] = None,
        status: Optional[Dict] = None,
    ) -> UnifiedEvent:
        return UnifiedEvent(
            timestamp=now,
            source_system="shelly",
            source_device_id=device_id,
            device_name=name,
            device_type="meter",
            location=location,
            event_type=event_type,
            severity=severity,  # type: ignore[arg-type]
            value=value,
            unit=unit,
            status=status or {},
            message=message,
            raw={},
        )
