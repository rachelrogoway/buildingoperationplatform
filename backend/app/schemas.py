from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field


SourceSystem = Literal["shelly", "yolink", "coolautomation", "mock"]
DeviceType = Literal["sensor", "relay", "meter", "hvac", "hub"]
Severity = Literal["info", "warning", "critical"]

EVENT_TYPES = {
    "DEVICE_ONLINE", "DEVICE_OFFLINE",
    "TEMPERATURE_READING", "TEMPERATURE_TOO_HIGH", "TEMPERATURE_TOO_LOW",
    "WATER_LEAK_DETECTED",
    "MOTION_AFTER_HOURS",
    "DOOR_OPEN_TOO_LONG",
    "POWER_READING", "POWER_TOO_HIGH", "ENERGY_WASTE_DETECTED",
    "HVAC_STATUS", "HVAC_ALARM", "HVAC_NOT_REACHING_SETPOINT",
    "BATTERY_LOW",
    "NETWORK_ISSUE",
    "UNKNOWN_ANOMALY",
}


class UnifiedEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime
    source_system: str
    source_device_id: str
    device_name: str
    device_type: str
    location: str = "Unknown"
    event_type: str
    severity: Severity = "info"
    value: Optional[float] = None
    unit: Optional[str] = None
    status: Dict[str, Any] = Field(default_factory=dict)
    message: str
    raw: Dict[str, Any] = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class DeviceOut(BaseModel):
    id: str
    source_system: str
    source_device_id: str
    device_name: str
    device_type: str
    location_name: str
    status: str
    last_seen_at: Optional[datetime] = None
    last_value: Optional[float] = None
    last_unit: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class EventOut(BaseModel):
    id: str
    timestamp: datetime
    source_system: str
    source_device_id: str
    device_name: str
    device_type: str
    location: str
    event_type: str
    severity: str
    value: Optional[float] = None
    unit: Optional[str] = None
    message: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertOut(BaseModel):
    id: str
    event_id: Optional[str] = None
    source_system: str
    device_name: str
    location: str
    severity: str
    status: str
    event_type: str
    summary: str
    recommended_action: Optional[str] = None
    ai_analysis: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AlertAcknowledge(BaseModel):
    assigned_to: Optional[str] = None


class DashboardStats(BaseModel):
    total_devices: int
    online_devices: int
    offline_devices: int
    open_alerts: int
    critical_alerts: int
    warning_alerts: int
    events_last_hour: int
    health_score: int  # 0–100


class WsMessage(BaseModel):
    type: str  # event | alert | stats
    data: Dict[str, Any]
