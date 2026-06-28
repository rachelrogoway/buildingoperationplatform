"""Scheduling Engine — manages user-defined recurring and one-time device actions.

Schedules are stored in the scheduled_actions table. On startup, all approved
enabled schedules are loaded into APScheduler. When a schedule fires, it creates
a DeviceAction row and dispatches the command to the target system.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.device_action import DeviceAction
from app.models.scheduled_action import ScheduledAction

logger = logging.getLogger(__name__)

_scheduler: Optional[AsyncIOScheduler] = None


async def _execute_scheduled(schedule_id: uuid.UUID) -> None:
    """Called by APScheduler when a schedule fires."""
    from app.services.device_control_service import execute_action

    async with AsyncSessionLocal() as db:
        schedule = await db.get(ScheduledAction, schedule_id)
        if not schedule or not schedule.enabled or not schedule.approved:
            return

        action = DeviceAction(
            id=uuid.uuid4(),
            target_system=schedule.target_system,
            target_device_id=schedule.target_device_id or "",
            target_device_name=schedule.target_device_name or "",
            action_type=schedule.action_type,
            parameters=schedule.parameters,
            status="executing",
            initiated_by="schedule",
            schedule_id=schedule_id,
        )
        db.add(action)
        await db.flush()

        result = await execute_action(schedule.action_type, schedule.target_system, schedule.parameters or {})

        action.status = "success" if result.success else "failed"
        action.result = result.to_dict()
        action.error_message = result.error
        action.executed_at = datetime.now(timezone.utc)
        schedule.last_run_at = action.executed_at
        await db.commit()

        logger.info(
            "Schedule '%s' fired — %s/%s — %s",
            schedule.name, schedule.target_system, schedule.action_type,
            "ok" if result.success else f"FAILED: {result.error}",
        )


def _job_id(schedule_id: uuid.UUID) -> str:
    return f"schedule:{schedule_id}"


async def register_schedule(schedule: ScheduledAction) -> None:
    """Add or replace a schedule in APScheduler."""
    global _scheduler
    if _scheduler is None or not schedule.approved or not schedule.enabled:
        return

    job_id = _job_id(schedule.id)

    if schedule.schedule_type == "cron" and schedule.cron_expression:
        parts = schedule.cron_expression.strip().split()
        if len(parts) == 5:
            minute, hour, day, month, day_of_week = parts
            _scheduler.add_job(
                _execute_scheduled,
                "cron",
                args=[schedule.id],
                id=job_id,
                replace_existing=True,
                minute=minute, hour=hour, day=day, month=month, day_of_week=day_of_week,
            )
            logger.info("Registered cron schedule '%s': %s", schedule.name, schedule.cron_expression)

    elif schedule.schedule_type == "one_time" and schedule.run_at:
        if schedule.run_at > datetime.now(timezone.utc):
            _scheduler.add_job(
                _execute_scheduled,
                "date",
                args=[schedule.id],
                id=job_id,
                replace_existing=True,
                run_date=schedule.run_at,
            )
            logger.info("Registered one-time schedule '%s': %s", schedule.name, schedule.run_at)


async def unregister_schedule(schedule_id: uuid.UUID) -> None:
    global _scheduler
    if _scheduler:
        try:
            _scheduler.remove_job(_job_id(schedule_id))
        except Exception:
            pass


async def start(scheduler: AsyncIOScheduler) -> None:
    """Load all approved enabled schedules from DB into APScheduler."""
    global _scheduler
    _scheduler = scheduler

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ScheduledAction).where(
                ScheduledAction.enabled == True,
                ScheduledAction.approved == True,
            )
        )
        schedules = result.scalars().all()
        for s in schedules:
            await register_schedule(s)
        logger.info("Scheduling engine loaded %d active schedules", len(schedules))


async def get_schedules(db: AsyncSession) -> List[ScheduledAction]:
    result = await db.execute(select(ScheduledAction).order_by(ScheduledAction.created_at.desc()))
    return result.scalars().all()
