"""Add scheduled_actions and device_actions tables (Action Bus / Scheduling Engine)

Revision ID: 003
Revises: 002
Create Date: 2026-06-24
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scheduled_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("target_system", sa.String(50), nullable=False),
        sa.Column("target_device_id", sa.String(200), nullable=True),
        sa.Column("target_device_name", sa.String(200), nullable=True),
        sa.Column("action_type", sa.String(100), nullable=False),
        sa.Column("parameters", postgresql.JSONB(), nullable=True),
        sa.Column("schedule_type", sa.String(20), nullable=False),
        sa.Column("cron_expression", sa.String(100), nullable=True),
        sa.Column("run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("enabled", sa.Boolean(), default=True),
        sa.Column("approved", sa.Boolean(), default=False),
        sa.Column("approved_by", sa.String(200), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ai_suggested", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_scheduled_actions_target_system", "scheduled_actions", ["target_system"])
    op.create_index("ix_scheduled_actions_enabled", "scheduled_actions", ["enabled"])

    op.create_table(
        "device_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("target_system", sa.String(50), nullable=False),
        sa.Column("target_device_id", sa.String(200), nullable=False),
        sa.Column("target_device_name", sa.String(200), nullable=False),
        sa.Column("action_type", sa.String(100), nullable=False),
        sa.Column("parameters", postgresql.JSONB(), nullable=True),
        sa.Column("status", sa.String(30), default="pending_approval"),
        sa.Column("initiated_by", sa.String(100), default="user"),
        sa.Column("approved_by", sa.String(200), nullable=True),
        sa.Column("alert_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("schedule_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("result", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_device_actions_status", "device_actions", ["status"])
    op.create_index("ix_device_actions_target_system", "device_actions", ["target_system"])
    op.create_index("ix_device_actions_created_at", "device_actions", ["created_at"])


def downgrade() -> None:
    op.drop_table("device_actions")
    op.drop_table("scheduled_actions")
