from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ScheduledAction(Base):
    """A recurring or one-time schedule pushed to a connected system."""
    __tablename__ = "scheduled_actions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_system: Mapped[str] = mapped_column(String(50), nullable=False)   # shelly | coolautomation | yolink
    target_device_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    target_device_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    action_type: Mapped[str] = mapped_column(String(100), nullable=False)    # hvac_on | hvac_off | relay_on | relay_off
    parameters: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True) # e.g. {"temperature": 22, "mode": "cool"}
    schedule_type: Mapped[str] = mapped_column(String(20), nullable=False)   # cron | one_time | occupancy
    cron_expression: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # e.g. "0 7 * * 1-5"
    run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)           # requires human approval
    approved_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ai_suggested: Mapped[bool] = mapped_column(Boolean, default=False)       # was this suggested by AI?
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
