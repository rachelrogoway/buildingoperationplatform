from __future__ import annotations

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.device import Device
from app.schemas import DeviceOut

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=List[DeviceOut])
async def list_devices(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).order_by(Device.device_name))
    devices = result.scalars().all()
    return [DeviceOut(
        id=str(d.id),
        source_system=d.source_system,
        source_device_id=d.source_device_id,
        device_name=d.device_name,
        device_type=d.device_type,
        location_name=d.location_name,
        status=d.status,
        last_seen_at=d.last_seen_at,
        last_value=d.last_value,
        last_unit=d.last_unit,
        created_at=d.created_at,
    ) for d in devices]


@router.get("/stats")
async def device_stats(db: AsyncSession = Depends(get_db)):
    total = await db.scalar(select(func.count(Device.id)))
    online = await db.scalar(select(func.count(Device.id)).where(Device.status == "online"))
    offline = await db.scalar(select(func.count(Device.id)).where(Device.status == "offline"))
    return {"total": total, "online": online, "offline": offline}


@router.get("/{device_id}", response_model=DeviceOut)
async def get_device(device_id: UUID, db: AsyncSession = Depends(get_db)):
    device = await db.get(Device, device_id)
    if not device:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Device not found")
    return DeviceOut(
        id=str(device.id),
        source_system=device.source_system,
        source_device_id=device.source_device_id,
        device_name=device.device_name,
        device_type=device.device_type,
        location_name=device.location_name,
        status=device.status,
        last_seen_at=device.last_seen_at,
        last_value=device.last_value,
        last_unit=device.last_unit,
        created_at=device.created_at,
    )
