from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DeviceAction(Base):
    """A single command sent (or pending) for a connected device — audit trail + approval queue."""
    __tablename__ = "device_actions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    target_system: Mapped[str] = mapped_column(String(50), nullable=False)
    target_device_id: Mapped[str] = mapped_column(String(200), nullable=False)
    target_device_name: Mapped[str] = mapped_column(String(200), nullable=False)
    action_type: Mapped[str] = mapped_column(String(100), nullable=False)
    # e.g. relay_on | relay_off | relay_timer | hvac_on | hvac_off | hvac_set_temp | hvac_set_mode | reboot | diagnostics
    parameters: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending_approval")
    # pending_approval | approved | executing | success | failed | rejected
    initiated_by: Mapped[str] = mapped_column(String(100), default="user")  # user | ai | schedule
    approved_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    alert_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    schedule_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    result: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)     # raw response from device
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
