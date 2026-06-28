from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.event import Event
from app.schemas import EventOut

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=List[EventOut])
async def list_events(
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    severity: Optional[str] = None,
    source_system: Optional[str] = None,
    event_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(Event).order_by(desc(Event.timestamp))
    if severity:
        q = q.where(Event.severity == severity)
    if source_system:
        q = q.where(Event.source_system == source_system)
    if event_type:
        q = q.where(Event.event_type == event_type)
    q = q.offset(offset).limit(limit)
    result = await db.execute(q)
    events = result.scalars().all()
    return [EventOut(
        id=str(e.id),
        timestamp=e.timestamp,
        source_system=e.source_system,
        source_device_id=e.source_device_id,
        device_name=e.device_name,
        device_type=e.device_type,
        location=e.location,
        event_type=e.event_type,
        severity=e.severity,
        value=e.value,
        unit=e.unit,
        message=e.message,
        created_at=e.created_at,
    ) for e in events]


@router.get("/recent")
async def recent_events(count: int = Query(20, le=100), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Event).order_by(desc(Event.timestamp)).limit(count)
    )
    events = result.scalars().all()
    return [EventOut(
        id=str(e.id),
        timestamp=e.timestamp,
        source_system=e.source_system,
        source_device_id=e.source_device_id,
        device_name=e.device_name,
        device_type=e.device_type,
        location=e.location,
        event_type=e.event_type,
        severity=e.severity,
        value=e.value,
        unit=e.unit,
        message=e.message,
        created_at=e.created_at,
    ) for e in events]
