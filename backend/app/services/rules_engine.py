"""Rules engine — evaluates normalized events and decides if an alert should be created."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from app.schemas import UnifiedEvent

logger = logging.getLogger(__name__)


@dataclass
class RuleResult:
    should_alert: bool
    severity: str  # info | warning | critical
    summary: str
    recommended_action: Optional[str] = None
    request_ai: bool = False


def evaluate(event: UnifiedEvent) -> Optional[RuleResult]:
    """Return a RuleResult if the event should create an alert, else None."""

    et = event.event_type
    val = event.value

    # ── Critical rules ────────────────────────────────────────────────────────
    if et == "WATER_LEAK_DETECTED":
        return RuleResult(
            should_alert=True,
            severity="critical",
            summary=f"Water leak detected at {event.location} — {event.device_name}",
            recommended_action="Inspect immediately and shut off water supply if possible.",
            request_ai=True,
        )

    if et == "HVAC_ALARM":
        return RuleResult(
            should_alert=True,
            severity="critical",
            summary=f"HVAC alarm active on {event.device_name} at {event.location}",
            recommended_action="Check HVAC unit for faults. Service may be required.",
            request_ai=True,
        )

    if et == "DEVICE_OFFLINE":
        return RuleResult(
            should_alert=True,
            severity="critical",
            summary=f"{event.device_name} is offline at {event.location}",
            recommended_action="Verify device power and network connectivity.",
        )

    if et == "TEMPERATURE_TOO_HIGH":
        cause = "server/electrical room" if any(
            kw in event.location.lower() for kw in ["server", "electrical", "data"]
        ) else "room"
        return RuleResult(
            should_alert=True,
            severity="critical" if (val or 0) > 30 else "warning",
            summary=f"High temperature {val}°C in {event.location} ({event.device_name})",
            recommended_action=f"Check cooling for {cause}. Immediate action if > 30°C.",
            request_ai=(val or 0) > 30,
        )

    if et == "MOTION_AFTER_HOURS":
        return RuleResult(
            should_alert=True,
            severity="critical",
            summary=f"Motion detected after hours at {event.location} ({event.device_name})",
            recommended_action="Verify authorized personnel. Review access logs.",
            request_ai=True,
        )

    # ── Warning rules ─────────────────────────────────────────────────────────
    if et == "POWER_TOO_HIGH":
        return RuleResult(
            should_alert=True,
            severity="warning",
            summary=f"High power consumption {val}W on {event.device_name} at {event.location}",
            recommended_action="Investigate load. Check for equipment left running unnecessarily.",
        )

    if et == "ENERGY_WASTE_DETECTED":
        return RuleResult(
            should_alert=True,
            severity="warning",
            summary=f"Energy waste detected — {event.device_name} at {event.location}: {event.message}",
            recommended_action="Review scheduled operations and consider auto-shutdown rules.",
            request_ai=True,
        )

    if et == "HVAC_NOT_REACHING_SETPOINT":
        return RuleResult(
            should_alert=True,
            severity="warning",
            summary=f"HVAC not reaching setpoint at {event.location} ({event.device_name})",
            recommended_action="Check filter, refrigerant, and airflow. Schedule maintenance.",
            request_ai=True,
        )

    if et == "DOOR_OPEN_TOO_LONG":
        return RuleResult(
            should_alert=True,
            severity="warning",
            summary=f"Door open too long at {event.location} ({event.device_name})",
            recommended_action="Check if door is physically stuck or propped open.",
        )

    if et == "BATTERY_LOW":
        return RuleResult(
            should_alert=True,
            severity="warning",
            summary=f"Low battery on {event.device_name} at {event.location} ({val}%)",
            recommended_action="Replace battery soon to avoid sensor outage.",
        )

    if et == "TEMPERATURE_TOO_LOW":
        return RuleResult(
            should_alert=True,
            severity="warning",
            summary=f"Low temperature {val}°C at {event.location} ({event.device_name})",
            recommended_action="Check heating system and pipe insulation.",
        )

    if et == "NETWORK_ISSUE":
        return RuleResult(
            should_alert=True,
            severity="warning",
            summary=f"Network issue on {event.device_name} at {event.location}",
            recommended_action="Check network connectivity and router/switch status.",
        )

    return None
