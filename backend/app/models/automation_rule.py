from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AutomationRule(Base):
    __tablename__ = "automation_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # critical | warning | info
    event_types: Mapped[dict] = mapped_column(JSONB, default=list)     # list of event_type strings
    conditions: Mapped[dict] = mapped_column(JSONB, default=dict)      # threshold conditions
    actions: Mapped[dict] = mapped_column(JSONB, default=list)         # list of action strings
    source_systems: Mapped[dict] = mapped_column(JSONB, default=list)  # shelly | yolink | coolautomation
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    request_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
