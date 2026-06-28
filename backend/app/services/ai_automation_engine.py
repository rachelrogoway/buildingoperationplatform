"""AI Automation Engine — orchestrates AI analysis and downstream actions for building events.

This module is the plan-level entry point described in the architecture. It wraps
AIAnalysisService and adds persistence to ai_analysis_results and action_logs,
cross-system context collection, and email logging.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.action_log import ActionLog
from app.models.ai_analysis_result import AIAnalysisResult
from app.models.alert import Alert
from app.models.email_log import EmailLog
from app.models.event import Event
from app.schemas import UnifiedEvent
from app.services.ai_analysis_service import AIAnalysisResult as AIResult
from app.services.ai_analysis_service import ai_service

logger = logging.getLogger(__name__)


async def fetch_cross_system_context(
    event: UnifiedEvent,
    db: AsyncSession,
    window_hours: int = 2,
) -> List[Dict[str, Any]]:
    """Return recent events from ALL systems within the time window for cross-system correlation."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    result = await db.execute(
        select(Event)
        .where(Event.timestamp >= cutoff)
        .order_by(Event.timestamp.desc())
        .limit(20)
    )
    rows = result.scalars().all()
    return [
        {
            "source_system": r.source_system,
            "device_name": r.device_name,
            "location": r.location,
            "event_type": r.event_type,
            "severity": r.severity,
            "message": r.message,
        }
        for r in rows
    ]


async def run_analysis(
    alert_id: uuid.UUID,
    event_id: Optional[uuid.UUID],
    event: UnifiedEvent,
    context: List[Dict[str, Any]],
    db: AsyncSession,
) -> Optional[AIResult]:
    """Run AI analysis, persist results, log the action. Returns the AIResult or None."""
    result = await ai_service.analyze(event, context)
    if not result:
        return None

    # Persist to ai_analysis_results table
    ai_row = AIAnalysisResult(
        id=uuid.uuid4(),
        alert_id=alert_id,
        event_id=event_id,
        source_system=event.source_system,
        event_type=event.event_type,
        device_name=event.device_name,
        location=event.location,
        summary=result.summary,
        severity=result.severity,
        probable_cause=result.probable_cause,
        recommended_action=result.recommended_action,
        should_email_manager=result.should_email_manager,
        email_subject=result.email_subject,
        email_body=result.email_body,
        dashboard_message=result.dashboard_message,
        raw_response=result.raw,
    )
    db.add(ai_row)

    # Log the AI analysis action
    db.add(ActionLog(
        id=uuid.uuid4(),
        alert_id=alert_id,
        action_type="ai_analysis",
        source_system=event.source_system,
        device_name=event.device_name,
        status="success",
        initiated_by="system",
        details={"event_type": event.event_type, "severity": result.severity},
    ))

    await db.commit()
    return result


async def log_email(
    alert_id: Optional[uuid.UUID],
    recipient: str,
    subject: str,
    body: str,
    sent: bool,
    send_method: str,
    db: AsyncSession,
    error: Optional[str] = None,
) -> None:
    db.add(EmailLog(
        id=uuid.uuid4(),
        alert_id=alert_id,
        recipient=recipient,
        subject=subject,
        body=body,
        sent=sent,
        send_method=send_method,
        error_message=error,
    ))
    await db.commit()


async def log_action(
    action_type: str,
    db: AsyncSession,
    alert_id: Optional[uuid.UUID] = None,
    source_system: Optional[str] = None,
    device_name: Optional[str] = None,
    status: str = "success",
    initiated_by: str = "system",
    details: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
) -> None:
    db.add(ActionLog(
        id=uuid.uuid4(),
        alert_id=alert_id,
        action_type=action_type,
        source_system=source_system,
        device_name=device_name,
        status=status,
        initiated_by=initiated_by,
        details=details,
        error_message=error,
    ))
    await db.commit()
