"""Action service — saves events/alerts to DB and broadcasts to WebSocket clients."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert
from app.models.device import Device
from app.models.event import Event
from app.schemas import UnifiedEvent
from app.services.rules_engine import RuleResult

logger = logging.getLogger(__name__)


async def upsert_device(db: AsyncSession, event: UnifiedEvent) -> None:
    result = await db.execute(
        select(Device).where(
            Device.source_system == event.source_system,
            Device.source_device_id == event.source_device_id,
        )
    )
    device = result.scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if device is None:
        device = Device(
            id=uuid.uuid4(),
            source_system=event.source_system,
            source_device_id=event.source_device_id,
            device_name=event.device_name,
            device_type=event.device_type,
            location_name=event.location,
            status="online",
            last_seen_at=now,
            last_value=event.value,
            last_unit=event.unit,
        )
        db.add(device)
    else:
        device.device_name = event.device_name
        device.location_name = event.location
        device.last_seen_at = now
        if event.value is not None:
            device.last_value = event.value
            device.last_unit = event.unit
        if event.event_type == "DEVICE_OFFLINE":
            device.status = "offline"
        else:
            device.status = "online"


async def save_event(db: AsyncSession, event: UnifiedEvent) -> Event:
    db_event = Event(
        id=uuid.UUID(event.id) if event.id else uuid.uuid4(),
        timestamp=event.timestamp,
        source_system=event.source_system,
        source_device_id=event.source_device_id,
        device_name=event.device_name,
        device_type=event.device_type,
        location=event.location,
        event_type=event.event_type,
        severity=event.severity,
        value=event.value,
        unit=event.unit,
        status=event.status,
        message=event.message,
        raw=event.raw,
    )
    db.add(db_event)
    await db.flush()
    return db_event


async def create_alert(
    db: AsyncSession,
    event: UnifiedEvent,
    db_event: Event,
    rule_result: RuleResult,
) -> Alert:
    alert = Alert(
        id=uuid.uuid4(),
        event_id=db_event.id,
        source_system=event.source_system,
        device_name=event.device_name,
        location=event.location,
        severity=rule_result.severity,
        status="open",
        event_type=event.event_type,
        summary=rule_result.summary,
        recommended_action=rule_result.recommended_action,
    )
    db.add(alert)
    await db.flush()
    return alert
