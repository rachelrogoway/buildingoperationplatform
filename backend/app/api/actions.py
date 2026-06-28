"""Actions API — submit, approve, reject, and list device actions."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.device_action import DeviceAction

router = APIRouter(prefix="/actions", tags=["actions"])


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


class ActionRequest(BaseModel):
    target_system: str
    target_device_id: str
    target_device_name: str
    action_type: str
    parameters: Optional[Dict[str, Any]] = None
    initiated_by: str = "user"
    alert_id: Optional[str] = None


class ActionResponse(BaseModel):
    id: str
    target_system: str
    target_device_id: str
    target_device_name: str
    action_type: str
    parameters: Optional[Dict[str, Any]]
    status: str
    initiated_by: str
    approved_by: Optional[str]
    result: Optional[Dict[str, Any]]
    error_message: Optional[str]
    created_at: str
    executed_at: Optional[str]


def _serialize(a: DeviceAction) -> Dict[str, Any]:
    return {
        "id": str(a.id),
        "target_system": a.target_system,
        "target_device_id": a.target_device_id,
        "target_device_name": a.target_device_name,
        "action_type": a.action_type,
        "parameters": a.parameters,
        "status": a.status,
        "initiated_by": a.initiated_by,
        "approved_by": a.approved_by,
        "alert_id": str(a.alert_id) if a.alert_id else None,
        "schedule_id": str(a.schedule_id) if a.schedule_id else None,
        "result": a.result,
        "error_message": a.error_message,
        "created_at": a.created_at.isoformat(),
        "executed_at": a.executed_at.isoformat() if a.executed_at else None,
    }


@router.post("")
async def create_action(req: ActionRequest, db: AsyncSession = Depends(get_db)):
    """Submit a device action. Starts in pending_approval state — requires approval before execution."""
    action = DeviceAction(
        id=uuid.uuid4(),
        target_system=req.target_system,
        target_device_id=req.target_device_id,
        target_device_name=req.target_device_name,
        action_type=req.action_type,
        parameters=req.parameters,
        status="pending_approval",
        initiated_by=req.initiated_by,
        alert_id=uuid.UUID(req.alert_id) if req.alert_id else None,
    )
    db.add(action)
    await db.commit()
    return _serialize(action)


@router.post("/{action_id}/approve")
async def approve_action(action_id: str, approved_by: str = "operator", db: AsyncSession = Depends(get_db)):
    """Approve and immediately execute a pending action."""
    from app.services.device_control_service import execute_action
    from app.services.action_bus import action_bus

    action = await db.get(DeviceAction, uuid.UUID(action_id))
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    if action.status != "pending_approval":
        raise HTTPException(status_code=400, detail=f"Action is already {action.status}")

    action.status = "executing"
    action.approved_by = approved_by
    await db.commit()

    result = await execute_action(action.action_type, action.target_system, action.parameters or {})

    action.status = "success" if result.success else "failed"
    action.result = result.to_dict()
    action.error_message = result.error
    action.executed_at = datetime.now(timezone.utc)
    await db.commit()

    # Broadcast result to dashboard
    await action_bus.publish_action_result({
        "action_id": str(action.id),
        "target_system": action.target_system,
        "action_type": action.action_type,
        "target_device_name": action.target_device_name,
        "status": action.status,
        "error": result.error,
    })

    return _serialize(action)


@router.post("/{action_id}/reject")
async def reject_action(action_id: str, reason: str = "", db: AsyncSession = Depends(get_db)):
    action = await db.get(DeviceAction, uuid.UUID(action_id))
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    action.status = "rejected"
    action.error_message = reason or "Rejected by operator"
    await db.commit()
    return _serialize(action)


@router.get("")
async def list_actions(limit: int = 50, status: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    q = select(DeviceAction).order_by(DeviceAction.created_at.desc()).limit(limit)
    if status:
        q = q.where(DeviceAction.status == status)
    result = await db.execute(q)
    return [_serialize(a) for a in result.scalars().all()]


@router.get("/pending")
async def list_pending_actions(db: AsyncSession = Depends(get_db)):
    """Return all actions awaiting operator approval."""
    result = await db.execute(
        select(DeviceAction)
        .where(DeviceAction.status == "pending_approval")
        .order_by(DeviceAction.created_at.desc())
    )
    return [_serialize(a) for a in result.scalars().all()]
