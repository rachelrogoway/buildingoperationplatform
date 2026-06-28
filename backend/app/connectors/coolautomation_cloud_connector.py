"""CoolAutomation Cloud connector — CoolRemote REST API (control.coolremote.net / professional.coolremote.net).

How to find your API credentials:
  - Username / password: same as your CoolRemote portal login
  - COOLAUTOMATION_BASE_URL: leave blank — the connector will use the default CoolRemote API base
    OR set it explicitly to https://api.coolremote.net

CoolRemote REST API (v1):
  POST   /auth/local        { username, password }  → { token }
  GET    /users/me/customers                         → list of customers
  GET    /customers/{cid}/sites                      → list of sites
  GET    /sites/{sid}/units                          → all indoor units at a site
  GET    /units/{uid}                                → unit status
  GET    /sites/{sid}/traps                          → active alarms for a site
"""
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

DEFAULT_API_BASE = "https://api.coolremote.net"
AUTH_PATH = "/api/v2/users/authenticate"
AFTER_HOURS_START = 22
AFTER_HOURS_END = 6


class CoolRemoteAuthService:
    def __init__(self, base: str, username: str, password: str) -> None:
        self._base = base.rstrip("/")
        self._username = username
        self._password = password
        self._token: Optional[str] = None
        self._expires_at: float = 0.0

    async def get_token(self) -> str:
        if self._token and time.time() < self._expires_at - 60:
            return self._token
        await self._login()
        return self._token  # type: ignore[return-value]

    async def _login(self) -> None:
        url = f"{self._base}{AUTH_PATH}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                url,
                json={
                    "username": self._username,
                    "password": self._password,
                    "appId": "CoolCommercial",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        # Log full response so we can see the token field name
        logger.info("CoolRemote auth response: %s", data)

        def _dig(d: Any, *keys: str) -> Optional[str]:
            for k in keys:
                v = d.get(k) if isinstance(d, dict) else None
                if v and isinstance(v, str):
                    return v
            return None

        token = (
            _dig(data, "token", "access_token", "jwt", "accessToken", "id_token", "idToken")
            or _dig(data.get("data") or {}, "token", "access_token", "jwt", "accessToken")
            or _dig(data.get("user") or {}, "token", "access_token")
        )
        if not token:
            raise RuntimeError(
                f"CoolRemote login returned 200 but no token found. "
                f"Full response: {data}"
            )
        self._token = token
        self._expires_at = time.time() + 82800  # 23 h
        logger.info("CoolRemote authenticated OK — token starts with: %s…", token[:20])

    def headers(self, token: str) -> Dict[str, str]:
        return {"x-access-token": token}


class CoolAutomationCloudConnector(BaseConnector):
    name = "coolautomation"
    poll_interval = 25

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(event_bus)
        settings = get_settings()
        self._base = (settings.coolautomation_base_url or DEFAULT_API_BASE).rstrip("/")
        username = settings.coolautomation_username or ""
        password = settings.coolautomation_password or ""
        self._auth: Optional[CoolRemoteAuthService] = None
        self._units: List[Dict[str, Any]] = []
        self._site_ids: List[str] = []
        self._poll_count = 0

        if username and password:
            self._auth = CoolRemoteAuthService(self._base, username, password)

    async def start(self) -> None:
        if not self._auth:
            self.logger.info("CoolRemote credentials not configured — connector disabled")
            return
        try:
            await self._discover()
        except Exception as exc:
            self.logger.error("CoolRemote discovery failed: %s", exc)

    async def poll(self) -> List[UnifiedEvent]:
        if not self._auth:
            return []

        self._poll_count += 1
        events: List[UnifiedEvent] = []

        # Re-discover every 20 cycles (~8 min)
        if not self._units or self._poll_count % 20 == 0:
            try:
                await self._discover()
            except Exception as exc:
                self.logger.warning("CoolRemote re-discovery failed: %s", exc)

        # Poll all unit statuses
        for unit in self._units:
            unit_events = await self._poll_unit(unit)
            events.extend(unit_events)

        # Poll alarms every 4 cycles
        if self._poll_count % 4 == 0:
            for site_id in self._site_ids:
                alarm_events = await self._poll_site_alarms(site_id)
                events.extend(alarm_events)

        return events

    async def _discover(self) -> None:
        token = await self._auth.get_token()  # type: ignore[union-attr]
        hdrs = self._auth.headers(token)  # type: ignore[union-attr]
        base = self._base

        async with httpx.AsyncClient(timeout=12.0) as client:
            self._units = []
            self._site_ids = []

            # ── Step 1: get sites ─────────────────────────────────────────────
            # CoolRemote v2 may expose sites directly or via customers.
            # Try direct sites endpoint first.
            sites: list = []
            for sites_path in ["/api/v2/sites", "/api/v2/customers/sites"]:
                try:
                    r = await client.get(f"{base}{sites_path}", headers=hdrs)
                    if r.status_code == 404:
                        continue
                    r.raise_for_status()
                    body = r.json()
                    sites = body if isinstance(body, list) else body.get("data", [])
                    self.logger.info("CoolRemote: got %d sites via %s", len(sites), sites_path)
                    break
                except Exception as exc:
                    self.logger.debug("CoolRemote sites path %s failed: %s", sites_path, exc)

            if not sites:
                # Fallback: get customers first, then sites per customer
                try:
                    r = await client.get(f"{base}/api/v2/users/me", headers=hdrs)
                    r.raise_for_status()
                    me = r.json()
                    customer_ids = [c.get("id") for c in (me.get("customers") or []) if c.get("id")]
                    for cid in customer_ids:
                        r2 = await client.get(f"{base}/api/v2/customers/{cid}/sites", headers=hdrs)
                        if r2.status_code == 200:
                            body = r2.json()
                            sites.extend(body if isinstance(body, list) else body.get("data", []))
                except Exception as exc:
                    self.logger.warning("CoolRemote customer discovery failed: %s", exc)

            # ── Step 2: get units per site ────────────────────────────────────
            for site in sites:
                sid = str(site.get("id") or site.get("siteId") or "")
                if not sid:
                    continue
                self._site_ids.append(sid)
                site_name = site.get("name") or site.get("siteName") or sid

                try:
                    ur = await client.get(f"{base}/api/v2/sites/{sid}/units", headers=hdrs)
                    ur.raise_for_status()
                    body = ur.json()
                    units = body if isinstance(body, list) else body.get("data", [])
                    for u in units:
                        u["_site_id"] = sid
                        u["_site_name"] = site_name
                        self._units.append(u)
                except Exception as exc:
                    self.logger.debug("CoolRemote units for site %s failed: %s", sid, exc)

        self.logger.info(
            "CoolRemote discovered %d units across %d sites",
            len(self._units), len(self._site_ids),
        )

    async def _poll_unit(self, unit: Dict[str, Any]) -> List[UnifiedEvent]:
        unit_id = str(unit.get("id") or unit.get("unitId", ""))
        unit_name = unit.get("name") or unit.get("unitName") or f"Unit-{unit_id}"
        location = unit.get("_site_name") or unit.get("zone") or "Unknown"
        events: List[UnifiedEvent] = []
        now = datetime.now(timezone.utc)

        try:
            token = await self._auth.get_token()  # type: ignore[union-attr]
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(
                    f"{self._base}/api/v2/units/{unit_id}",
                    headers=self._auth.headers(token),  # type: ignore[union-attr]
                )
                r.raise_for_status()
                data = r.json()
                if isinstance(data, dict) and "data" in data:
                    data = data["data"]
        except Exception as exc:
            self.logger.debug("CoolRemote unit %s poll failed: %s", unit_id, exc)
            return []

        # Normalize — CoolRemote may use different field names per firmware
        is_on = (
            data.get("activeOperationMode") not in (None, 0, "off", "OFF")
            or data.get("power") in (True, 1, "on", "ON")
            or data.get("operationStatus") == "on"
        )
        current_temp = (
            data.get("ambientTemperature")
            or data.get("roomTemperature")
            or data.get("indoorTemperature")
        )
        setpoint = (
            data.get("setpoint")
            or data.get("temperatureSetpoint")
            or data.get("coolingSetpoint")
        )
        mode_raw = data.get("activeOperationMode") or data.get("operationMode") or "cool"
        mode = str(mode_raw).lower()
        hour = now.hour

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
            status={"on": is_on, "mode": mode, "setpoint": setpoint},
            message=(
                f"{unit_name}: {'ON' if is_on else 'OFF'} "
                f"mode={mode} setpoint={setpoint}°C room={current_temp}°C"
            ),
            raw=data,
        ))

        # Not reaching setpoint
        if is_on and "cool" in mode and setpoint is not None and current_temp is not None:
            delta = float(current_temp) - float(setpoint)
            if delta > 3.0:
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
                    status={"setpoint": setpoint, "delta": round(delta, 1)},
                    message=(
                        f"{unit_name}: cooling but room {current_temp}°C "
                        f"is {delta:.1f}°C above setpoint {setpoint}°C"
                    ),
                    raw=data,
                ))

        # After-hours energy waste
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
                    f"{unit_name} running after hours "
                    f"({now.strftime('%H:%M')}) at {location}"
                ),
                raw=data,
            ))

        return events

    async def _poll_site_alarms(self, site_id: str) -> List[UnifiedEvent]:
        events: List[UnifiedEvent] = []
        now = datetime.now(timezone.utc)
        try:
            token = await self._auth.get_token()  # type: ignore[union-attr]
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(
                    f"{self._base}/api/v2/sites/{site_id}/traps",
                    headers=self._auth.headers(token),  # type: ignore[union-attr]
                )
                r.raise_for_status()
                data = r.json()
                alarms = data if isinstance(data, list) else data.get("data", [])
        except Exception as exc:
            self.logger.debug("CoolRemote alarms poll failed for site %s: %s", site_id, exc)
            return []

        for alarm in alarms:
            if not alarm:
                continue
            unit_id = str(alarm.get("unitId") or alarm.get("id", ""))
            unit_name = alarm.get("unitName") or alarm.get("name", f"Unit-{unit_id}")
            location = alarm.get("siteName") or alarm.get("zone", "Unknown")
            code = alarm.get("trapType") or alarm.get("alarmCode", "UNKNOWN")
            desc = alarm.get("description") or alarm.get("message", f"Alarm {code}")

            events.append(UnifiedEvent(
                timestamp=now,
                source_system="coolautomation",
                source_device_id=unit_id,
                device_name=unit_name,
                device_type="hvac",
                location=location,
                event_type="HVAC_ALARM",
                severity="critical",
                status={"alarm_code": code},
                message=f"HVAC alarm on {unit_name} at {location}: {desc}",
                raw=alarm,
            ))

        return events
