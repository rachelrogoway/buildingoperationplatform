"""Schedules API — create, approve, list, and delete scheduled device actions."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.scheduled_action import ScheduledAction

router = APIRouter(prefix="/schedules", tags=["schedules"])


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


class ScheduleRequest(BaseModel):
    name: str
    description: Optional[str] = None
    target_system: str                          # shelly | coolautomation | yolink
    target_device_id: Optional[str] = None
    target_device_name: Optional[str] = None
    action_type: str                            # hvac_on | hvac_off | relay_on | relay_off
    parameters: Optional[Dict[str, Any]] = None
    schedule_type: str                          # cron | one_time | occupancy
    cron_expression: Optional[str] = None      # "0 7 * * 1-5"
    run_at: Optional[str] = None               # ISO datetime for one_time
    ai_suggested: bool = False


def _serialize(s: ScheduledAction) -> Dict[str, Any]:
    return {
        "id": str(s.id),
        "name": s.name,
        "description": s.description,
        "target_system": s.target_system,
        "target_device_id": s.target_device_id,
        "target_device_name": s.target_device_name,
        "action_type": s.action_type,
        "parameters": s.parameters,
        "schedule_type": s.schedule_type,
        "cron_expression": s.cron_expression,
        "run_at": s.run_at.isoformat() if s.run_at else None,
        "enabled": s.enabled,
        "approved": s.approved,
        "approved_by": s.approved_by,
        "ai_suggested": s.ai_suggested,
        "last_run_at": s.last_run_at.isoformat() if s.last_run_at else None,
        "next_run_at": s.next_run_at.isoformat() if s.next_run_at else None,
        "created_at": s.created_at.isoformat(),
    }


@router.post("")
async def create_schedule(req: ScheduleRequest, db: AsyncSession = Depends(get_db)):
    """Create a new schedule (starts unapproved — requires approval to activate)."""
    from datetime import datetime, timezone
    run_at = datetime.fromisoformat(req.run_at) if req.run_at else None

    schedule = ScheduledAction(
        id=uuid.uuid4(),
        name=req.name,
        description=req.description,
        target_system=req.target_system,
        target_device_id=req.target_device_id,
        target_device_name=req.target_device_name,
        action_type=req.action_type,
        parameters=req.parameters,
        schedule_type=req.schedule_type,
        cron_expression=req.cron_expression,
        run_at=run_at,
        enabled=True,
        approved=False,
        ai_suggested=req.ai_suggested,
    )
    db.add(schedule)
    await db.commit()
    return _serialize(schedule)


@router.post("/{schedule_id}/approve")
async def approve_schedule(schedule_id: str, approved_by: str = "operator", db: AsyncSession = Depends(get_db)):
    """Approve a schedule — registers it in the scheduling engine immediately."""
    from app.services import scheduling_engine

    schedule = await db.get(ScheduledAction, uuid.UUID(schedule_id))
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    schedule.approved = True
    schedule.approved_by = approved_by
    await db.commit()

    await scheduling_engine.register_schedule(schedule)
    return _serialize(schedule)


@router.post("/{schedule_id}/disable")
async def disable_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    from app.services import scheduling_engine

    schedule = await db.get(ScheduledAction, uuid.UUID(schedule_id))
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    schedule.enabled = False
    await db.commit()
    await scheduling_engine.unregister_schedule(schedule.id)
    return _serialize(schedule)


@router.post("/{schedule_id}/enable")
async def enable_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    from app.services import scheduling_engine

    schedule = await db.get(ScheduledAction, uuid.UUID(schedule_id))
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    schedule.enabled = True
    await db.commit()
    if schedule.approved:
        await scheduling_engine.register_schedule(schedule)
    return _serialize(schedule)


@router.delete("/{schedule_id}")
async def delete_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    from app.services import scheduling_engine

    schedule = await db.get(ScheduledAction, uuid.UUID(schedule_id))
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    await scheduling_engine.unregister_schedule(schedule.id)
    await db.delete(schedule)
    await db.commit()
    return {"deleted": schedule_id}


@router.get("")
async def list_schedules(db: AsyncSession = Depends(get_db)):
    from app.services.scheduling_engine import get_schedules
    schedules = await get_schedules(db)
    return [_serialize(s) for s in schedules]
