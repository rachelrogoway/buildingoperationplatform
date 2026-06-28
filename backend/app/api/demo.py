"""Demo/mock endpoint — generates realistic test events for all three systems."""
from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, BackgroundTasks

from app.schemas import UnifiedEvent
from app.services.event_bus import event_bus

router = APIRouter(prefix="/demo", tags=["demo"])

LOCATIONS = ["Lobby", "Conference Room A", "Server Room", "Basement", "Rooftop", "Office Floor 2"]
SHELLY_DEVICES = [
    ("Main Electrical Meter", "192.168.1.50"),
    ("HVAC Circuit Breaker", "192.168.1.51"),
    ("Lighting Panel East", "192.168.1.52"),
]
YOLINK_DEVICES = [
    ("Conference Room Sensor", "YL001", "THSensor"),
    ("Basement Leak Detector", "YL002", "LeakSensor"),
    ("Server Room Sensor", "YL003", "THSensor"),
    ("Main Entrance Motion", "YL004", "MotionSensor"),
    ("Server Room Door", "YL005", "DoorSensor"),
]
HVAC_UNITS = [
    ("HVAC-1 Conference", "U1", "Conference Room A"),
    ("HVAC-2 Office", "U2", "Office Floor 2"),
    ("HVAC-3 Lobby", "U3", "Lobby"),
]


def _make_event(**kwargs) -> UnifiedEvent:
    return UnifiedEvent(timestamp=datetime.now(timezone.utc), **kwargs)


def _random_shelly_event() -> UnifiedEvent:
    name, ip = random.choice(SHELLY_DEVICES)
    location = random.choice(LOCATIONS)
    power = random.uniform(50, 5000)
    severity = "warning" if power > 3000 else "info"
    event_type = "POWER_TOO_HIGH" if power > 3000 else "POWER_READING"
    return _make_event(
        source_system="shelly",
        source_device_id=f"http://{ip}/rpc",
        device_name=name,
        device_type="meter",
        location=location,
        event_type=event_type,
        severity=severity,
        value=round(power, 1),
        unit="W",
        message=f"{name}: {power:.1f}W",
        status={"on": True},
        raw={"apower": power},
    )


def _random_yolink_event() -> UnifiedEvent:
    name, dev_id, dtype = random.choice(YOLINK_DEVICES)
    location = random.choice(LOCATIONS)

    if dtype == "LeakSensor":
        triggered = random.random() < 0.3
        return _make_event(
            source_system="yolink",
            source_device_id=dev_id,
            device_name=name,
            device_type="sensor",
            location=location,
            event_type="WATER_LEAK_DETECTED" if triggered else "DEVICE_ONLINE",
            severity="critical" if triggered else "info",
            message=f"Water leak {'DETECTED' if triggered else 'clear'} — {name} at {location}",
            raw={"alarm": triggered},
        )

    if dtype == "MotionSensor":
        hour = datetime.now().hour
        after_hours = hour >= 22 or hour < 6
        return _make_event(
            source_system="yolink",
            source_device_id=dev_id,
            device_name=name,
            device_type="sensor",
            location=location,
            event_type="MOTION_AFTER_HOURS" if after_hours else "DEVICE_ONLINE",
            severity="critical" if after_hours else "info",
            message=f"Motion at {name} ({'after hours' if after_hours else 'business hours'})",
            raw={"state": "alert"},
        )

    if dtype == "DoorSensor":
        open_min = random.randint(0, 20)
        return _make_event(
            source_system="yolink",
            source_device_id=dev_id,
            device_name=name,
            device_type="sensor",
            location=location,
            event_type="DOOR_OPEN_TOO_LONG" if open_min > 10 else "DEVICE_ONLINE",
            severity="warning" if open_min > 10 else "info",
            value=float(open_min),
            unit="min",
            message=f"{name} open {open_min} min",
            raw={"state": "open", "openRemind": open_min},
        )

    # THSensor
    temp = round(random.uniform(18, 35), 1)
    humidity = round(random.uniform(30, 80), 1)
    battery = random.randint(10, 100)
    events = []
    event_type = "TEMPERATURE_TOO_HIGH" if temp > 27 else ("TEMPERATURE_TOO_LOW" if temp < 15 else "TEMPERATURE_READING")
    severity = "warning" if event_type != "TEMPERATURE_READING" else "info"
    return _make_event(
        source_system="yolink",
        source_device_id=dev_id,
        device_name=name,
        device_type="sensor",
        location=location,
        event_type=event_type,
        severity=severity,
        value=temp,
        unit="C",
        status={"humidity": humidity, "battery": battery},
        message=f"{name}: {temp}°C, {humidity}% RH",
        raw={"temperature": temp, "humidity": humidity, "battery": battery},
    )


def _random_hvac_event() -> UnifiedEvent:
    name, unit_id, location = random.choice(HVAC_UNITS)
    is_on = random.random() > 0.3
    setpoint = random.choice([20, 21, 22, 23, 24])
    current_temp = round(random.uniform(19, 30), 1)
    alarm = random.random() < 0.15

    if alarm:
        return _make_event(
            source_system="coolautomation",
            source_device_id=unit_id,
            device_name=name,
            device_type="hvac",
            location=location,
            event_type="HVAC_ALARM",
            severity="critical",
            message=f"HVAC alarm on {name} at {location}: E01 communication error",
            status={"alarm_code": "E01"},
            raw={"alarmCode": "E01", "description": "communication error"},
        )

    not_cooling = is_on and current_temp > setpoint + 3
    event_type = "HVAC_NOT_REACHING_SETPOINT" if not_cooling else "HVAC_STATUS"
    severity = "warning" if not_cooling else "info"

    return _make_event(
        source_system="coolautomation",
        source_device_id=unit_id,
        device_name=name,
        device_type="hvac",
        location=location,
        event_type=event_type,
        severity=severity,
        value=current_temp,
        unit="C",
        status={"on": is_on, "mode": "cool", "setpoint": setpoint},
        message=(
            f"{name}: {'ON' if is_on else 'OFF'}, setpoint={setpoint}°C, room={current_temp}°C"
            + (" — NOT COOLING" if not_cooling else "")
        ),
        raw={"on": is_on, "setpoint": setpoint, "roomTemperature": current_temp},
    )


SCENARIOS = {
    "hvac_not_cooling": [
        lambda: _make_event(
            source_system="yolink", source_device_id="YL_CONF", device_name="Conference Room Sensor",
            device_type="sensor", location="Conference Room A",
            event_type="TEMPERATURE_TOO_HIGH", severity="warning", value=29.0, unit="C",
            message="Conference Room A: 29.0°C — too hot", raw={},
        ),
        lambda: _make_event(
            source_system="coolautomation", source_device_id="U1", device_name="HVAC-1 Conference",
            device_type="hvac", location="Conference Room A",
            event_type="HVAC_NOT_REACHING_SETPOINT", severity="warning", value=29.0, unit="C",
            status={"on": True, "mode": "cool", "setpoint": 22}, message="HVAC-1 Conference: ON, setpoint=22°C, room=29°C — NOT COOLING", raw={},
        ),
        lambda: _make_event(
            source_system="shelly", source_device_id="http://192.168.1.51/rpc", device_name="HVAC Circuit Breaker",
            device_type="meter", location="Electrical Room",
            event_type="POWER_TOO_HIGH", severity="warning", value=4200.0, unit="W",
            message="HVAC Circuit Breaker: 4200.0W — above threshold 3000W", raw={},
        ),
    ],
    "water_leak": [
        lambda: _make_event(
            source_system="yolink", source_device_id="YL002", device_name="Basement Leak Detector",
            device_type="sensor", location="Basement",
            event_type="WATER_LEAK_DETECTED", severity="critical",
            message="Water leak DETECTED — Basement Leak Detector at Basement", raw={"alarm": True},
        ),
    ],
    "critical_alert": [
        lambda: _make_event(
            source_system="yolink", source_device_id="YL002", device_name="Basement Leak Detector",
            device_type="sensor", location="Basement",
            event_type="WATER_LEAK_DETECTED", severity="critical",
            message="Water leak DETECTED — Basement Leak Detector at Basement", raw={"alarm": True},
        ),
        lambda: _make_event(
            source_system="coolautomation", source_device_id="U1", device_name="HVAC-1 Conference",
            device_type="hvac", location="Conference Room A",
            event_type="HVAC_ALARM", severity="critical",
            message="HVAC alarm on HVAC-1 Conference: E03 refrigerant leak fault",
            status={"alarm_code": "E03"}, raw={"alarmCode": "E03"},
        ),
    ],
    "auto_hvac_schedule": [
        lambda: _make_event(
            source_system="coolautomation", source_device_id="U2", device_name="HVAC-2 Office",
            device_type="hvac", location="Office Floor 2",
            event_type="ENERGY_WASTE_DETECTED", severity="warning",
            message="HVAC-2 Office running after hours (23:30) at Office Floor 2 — 3rd night this week",
            raw={},
        ),
        lambda: _make_event(
            source_system="shelly", source_device_id="http://192.168.1.50/rpc", device_name="Main Electrical Meter",
            device_type="meter", location="Electrical Room",
            event_type="POWER_TOO_HIGH", severity="warning", value=3800.0, unit="W",
            message="Main Electrical Meter: 3800.0W after hours — consistent pattern", raw={},
        ),
        lambda: _make_event(
            source_system="yolink", source_device_id="YL004", device_name="Main Entrance Motion",
            device_type="sensor", location="Lobby",
            event_type="DEVICE_ONLINE", severity="info",
            message="No motion detected — building confirmed unoccupied", raw={"state": "normal"},
        ),
    ],
    "energy_waste": [
        lambda: _make_event(
            source_system="shelly", source_device_id="http://192.168.1.50/rpc", device_name="Main Electrical Meter",
            device_type="meter", location="Electrical Room",
            event_type="POWER_TOO_HIGH", severity="warning", value=5500.0, unit="W",
            message="Main Electrical Meter: 5500.0W — high after hours", raw={},
        ),
        lambda: _make_event(
            source_system="coolautomation", source_device_id="U2", device_name="HVAC-2 Office",
            device_type="hvac", location="Office Floor 2",
            event_type="ENERGY_WASTE_DETECTED", severity="warning",
            message="HVAC-2 Office running after hours (23:00) at Office Floor 2 — possible energy waste", raw={},
        ),
        lambda: _make_event(
            source_system="yolink", source_device_id="YL004", device_name="Main Entrance Motion",
            device_type="sensor", location="Lobby",
            event_type="DEVICE_ONLINE", severity="info",
            message="No motion detected — building appears unoccupied", raw={"state": "normal"},
        ),
    ],
}


async def _publish_events(events: List[UnifiedEvent]) -> None:
    for event in events:
        await event_bus.publish_normalized(event)


@router.post("/random")
async def generate_random_event(background_tasks: BackgroundTasks):
    """Generate one random event from any system."""
    generators = [_random_shelly_event, _random_yolink_event, _random_hvac_event]
    event = random.choice(generators)()
    background_tasks.add_task(_publish_events, [event])
    return {"status": "published", "event_type": event.event_type, "device": event.device_name}


@router.post("/burst")
async def generate_burst(background_tasks: BackgroundTasks, count: int = 10):
    """Generate a burst of random events."""
    generators = [_random_shelly_event, _random_yolink_event, _random_hvac_event]
    events = [random.choice(generators)() for _ in range(min(count, 50))]
    background_tasks.add_task(_publish_events, events)
    return {"status": "published", "count": len(events)}


@router.post("/scenario/{scenario_name}")
async def trigger_scenario(scenario_name: str, background_tasks: BackgroundTasks):
    """Trigger a named demo scenario (hvac_not_cooling | water_leak | energy_waste)."""
    if scenario_name not in SCENARIOS:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_name}' not found. Available: {list(SCENARIOS.keys())}")
    events = [fn() for fn in SCENARIOS[scenario_name]]
    background_tasks.add_task(_publish_events, events)
    return {"status": "published", "scenario": scenario_name, "events": len(events)}


@router.get("/scenarios")
async def list_scenarios():
    return {"scenarios": list(SCENARIOS.keys())}
