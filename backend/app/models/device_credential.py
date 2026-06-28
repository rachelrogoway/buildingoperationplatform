from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DeviceCredential(Base):
    __tablename__ = "device_credentials"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_system: Mapped[str] = mapped_column(String(50), nullable=False)  # shelly | yolink | coolautomation
    credential_type: Mapped[str] = mapped_column(String(50), nullable=False)  # api_key | oauth | basic | digest
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    # Encrypted fields — store as opaque blobs; never log
    encrypted_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Non-sensitive config stored as JSON (URLs, device names, modes)
    config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(String(5), default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
