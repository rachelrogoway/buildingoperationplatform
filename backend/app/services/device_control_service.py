"""Device Control Service — dispatches approved commands to connected systems.

All actions that modify physical devices require prior approval (status=approved).
This service executes them and writes results back to DeviceAction rows.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class ControlResult:
    def __init__(self, success: bool, response: Any = None, error: Optional[str] = None) -> None:
        self.success = success
        self.response = response
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        return {"success": self.success, "response": self.response, "error": self.error}


# ── Shelly control ────────────────────────────────────────────────────────────

async def shelly_relay_set(device_url: str, on: bool, *, username: str = "", password: str = "") -> ControlResult:
    """Turn a Shelly relay on or off via local RPC."""
    base = device_url.rstrip("/")
    url = f"{base}/Switch.Set"
    params = {"id": 0, "on": "true" if on else "false"}
    auth = httpx.DigestAuth(username, password) if username and password else None
    try:
        async with httpx.AsyncClient(auth=auth, timeout=5.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            return ControlResult(success=True, response=resp.json())
    except Exception as exc:
        logger.error("Shelly relay_set failed for %s: %s", device_url, exc)
        return ControlResult(success=False, error=str(exc))


async def shelly_relay_timer(device_url: str, on: bool, duration_seconds: int, *, username: str = "", password: str = "") -> ControlResult:
    """Turn a Shelly relay on/off with an auto-revert timer."""
    base = device_url.rstrip("/")
    url = f"{base}/Switch.Set"
    params = {"id": 0, "on": "true" if on else "false", "toggle_after": duration_seconds}
    auth = httpx.DigestAuth(username, password) if username and password else None
    try:
        async with httpx.AsyncClient(auth=auth, timeout=5.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            return ControlResult(success=True, response=resp.json())
    except Exception as exc:
        logger.error("Shelly relay_timer failed for %s: %s", device_url, exc)
        return ControlResult(success=False, error=str(exc))


async def shelly_reboot(device_url: str, *, username: str = "", password: str = "") -> ControlResult:
    base = device_url.rstrip("/")
    auth = httpx.DigestAuth(username, password) if username and password else None
    try:
        async with httpx.AsyncClient(auth=auth, timeout=5.0) as client:
            resp = await client.get(f"{base}/Shelly.Reboot")
            resp.raise_for_status()
            return ControlResult(success=True, response=resp.json())
    except Exception as exc:
        return ControlResult(success=False, error=str(exc))


async def shelly_diagnostics(device_url: str, *, username: str = "", password: str = "") -> ControlResult:
    base = device_url.rstrip("/")
    auth = httpx.DigestAuth(username, password) if username and password else None
    try:
        async with httpx.AsyncClient(auth=auth, timeout=5.0) as client:
            resp = await client.get(f"{base}/Shelly.GetStatus")
            resp.raise_for_status()
            return ControlResult(success=True, response=resp.json())
    except Exception as exc:
        return ControlResult(success=False, error=str(exc))


# ── CoolAutomation control ────────────────────────────────────────────────────

async def _cool_token() -> Optional[str]:
    """Get a CoolRemote auth token (re-authenticates each call for simplicity)."""
    settings = get_settings()
    if not settings.coolautomation_username or not settings.coolautomation_password:
        return None
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.coolremote.net/api/v2/users/authenticate",
                json={"username": settings.coolautomation_username, "password": settings.coolautomation_password},
            )
            resp.raise_for_status()
            return resp.json()["data"]["token"]
    except Exception as exc:
        logger.error("CoolAutomation auth failed: %s", exc)
        return None


async def _cool_post(path: str, payload: Dict[str, Any]) -> ControlResult:
    token = await _cool_token()
    if not token:
        return ControlResult(success=False, error="CoolAutomation not authenticated")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"https://api.coolremote.net/api/v2{path}",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
            )
            resp.raise_for_status()
            return ControlResult(success=True, response=resp.json())
    except Exception as exc:
        logger.error("CoolAutomation %s failed: %s", path, exc)
        return ControlResult(success=False, error=str(exc))


async def hvac_set_power(unit_id: str, on: bool) -> ControlResult:
    return await _cool_post(f"/devices/{unit_id}/setActiveOperationStatus", {"value": 1 if on else 0})


async def hvac_set_temperature(unit_id: str, temperature: float) -> ControlResult:
    return await _cool_post(f"/devices/{unit_id}/setSetpoint", {"value": temperature})


async def hvac_set_mode(unit_id: str, mode: str) -> ControlResult:
    # mode: cool=0, heat=1, auto=2, fan=3, dry=4
    MODE_MAP = {"cool": 0, "heat": 1, "auto": 2, "fan": 3, "dry": 4}
    return await _cool_post(f"/devices/{unit_id}/setOperationMode", {"value": MODE_MAP.get(mode, 0)})


async def hvac_get_alarms(unit_id: str) -> ControlResult:
    token = await _cool_token()
    if not token:
        return ControlResult(success=False, error="CoolAutomation not authenticated")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://api.coolremote.net/api/v2/devices/{unit_id}/diagnostics",
                headers={"Authorization": f"Bearer {token}"},
            )
            resp.raise_for_status()
            return ControlResult(success=True, response=resp.json())
    except Exception as exc:
        return ControlResult(success=False, error=str(exc))


# ── Dispatcher ────────────────────────────────────────────────────────────────

async def execute_action(action_type: str, target_system: str, parameters: Dict[str, Any]) -> ControlResult:
    """Route an approved device action to the correct system handler."""
    settings = get_settings()

    if target_system == "shelly":
        device_url = parameters.get("device_url", "")
        username = parameters.get("username", "")
        password = parameters.get("password", "")
        if action_type == "relay_on":
            return await shelly_relay_set(device_url, on=True, username=username, password=password)
        if action_type == "relay_off":
            return await shelly_relay_set(device_url, on=False, username=username, password=password)
        if action_type == "relay_timer":
            return await shelly_relay_timer(device_url, on=parameters.get("on", True),
                                            duration_seconds=int(parameters.get("duration_seconds", 60)),
                                            username=username, password=password)
        if action_type == "reboot":
            return await shelly_reboot(device_url, username=username, password=password)
        if action_type == "diagnostics":
            return await shelly_diagnostics(device_url, username=username, password=password)

    if target_system == "coolautomation":
        unit_id = parameters.get("unit_id", "")
        if action_type == "hvac_on":
            return await hvac_set_power(unit_id, on=True)
        if action_type == "hvac_off":
            return await hvac_set_power(unit_id, on=False)
        if action_type == "hvac_set_temperature":
            return await hvac_set_temperature(unit_id, float(parameters.get("temperature", 22)))
        if action_type == "hvac_set_mode":
            return await hvac_set_mode(unit_id, parameters.get("mode", "cool"))
        if action_type == "hvac_diagnostics":
            return await hvac_get_alarms(unit_id)

    return ControlResult(success=False, error=f"Unknown action: {target_system}/{action_type}")
