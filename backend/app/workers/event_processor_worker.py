"""Event processor — reads normalized events, runs rules engine, persists to DB, broadcasts via WebSocket.

AI analysis is triggered for:
  - Any critical event
  - A warning event that has occurred 3+ times in the last 30 minutes for the same device
"""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Deque, Dict

from app.database import AsyncSessionLocal
from app.schemas import UnifiedEvent
from app.services import action_service
from app.services.event_bus import STREAM_NORMALIZED, event_bus
from app.services.rules_engine import evaluate

logger = logging.getLogger(__name__)

_task: asyncio.Task | None = None

# In-memory tracker: device_key → deque of recent warning timestamps
_warning_tracker: Dict[str, Deque[datetime]] = defaultdict(lambda: deque(maxlen=20))
_WARNING_WINDOW = timedelta(minutes=30)
_WARNING_THRESHOLD = 3


def _should_run_ai(event: UnifiedEvent, rule_severity: str) -> bool:
    if rule_severity == "critical":
        return True
    if rule_severity == "warning":
        key = f"{event.source_system}:{event.source_device_id}:{event.event_type}"
        now = datetime.now(timezone.utc)
        tracker = _warning_tracker[key]
        tracker.append(now)
        cutoff = now - _WARNING_WINDOW
        recent = sum(1 for t in tracker if t >= cutoff)
        return recent >= _WARNING_THRESHOLD
    return False


async def _fetch_context_events(event: UnifiedEvent, db) -> list:
    # Cross-system context: include events from all systems so AI can correlate
    # (e.g. high Shelly power + CoolAutomation not cooling + YoLink high temperature)
    from app.services.ai_automation_engine import fetch_cross_system_context
    return await fetch_cross_system_context(event, db, window_hours=2)


async def _process_loop() -> None:
    logger.info("Event processor started")
    consumer_name = "processor-1"

    while True:
        try:
            events = await event_bus.read_normalized_events(consumer=consumer_name)
            for event in events:
                await _handle_event(event)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Event processor error: %s", exc, exc_info=True)
            await asyncio.sleep(1)
        await asyncio.sleep(0.1)


async def _handle_event(event: UnifiedEvent) -> None:
    from app.api.websocket import ws_manager

    async with AsyncSessionLocal() as db:
        try:
            await action_service.upsert_device(db, event)
            db_event = await action_service.save_event(db, event)

            rule_result = evaluate(event)
            alert_data = None

            if rule_result and rule_result.should_alert:
                alert = await action_service.create_alert(db, event, db_event, rule_result)
                await db.flush()

                # Trigger AI analysis for critical or repeated warnings
                if _should_run_ai(event, rule_result.severity):
                    context = await _fetch_context_events(event, db)
                    asyncio.create_task(
                        _run_ai_and_update(
                            alert_id=alert.id,
                            event=event,
                            context=context,
                        )
                    )

                await db.commit()
                alert_data = {
                    "id": str(alert.id),
                    "severity": alert.severity,
                    "summary": alert.summary,
                    "source_system": alert.source_system,
                    "device_name": alert.device_name,
                    "location": alert.location,
                    "event_type": alert.event_type,
                    "recommended_action": alert.recommended_action,
                    "ai_analysis": alert.ai_analysis,
                    "created_at": alert.created_at.isoformat(),
                }
            else:
                await db.commit()

            ws_payload = {
                "type": "event",
                "data": {
                    "id": str(db_event.id),
                    "timestamp": event.timestamp.isoformat(),
                    "source_system": event.source_system,
                    "device_name": event.device_name,
                    "location": event.location,
                    "event_type": event.event_type,
                    "severity": event.severity,
                    "value": event.value,
                    "unit": event.unit,
                    "message": event.message,
                },
            }
            await ws_manager.broadcast(ws_payload)

            if alert_data:
                await ws_manager.broadcast({"type": "alert", "data": alert_data})

        except Exception as exc:
            await db.rollback()
            logger.error("Failed to handle event %s: %s", event.id, exc, exc_info=True)


async def _run_ai_and_update(alert_id, event: UnifiedEvent, context: list) -> None:
    from app.api.websocket import ws_manager
    from app.config import get_settings
    from app.models.alert import Alert
    from app.services.ai_automation_engine import log_email, run_analysis
    from app.services.email_service import send_alert_email

    logger.info("Running AI analysis for alert %s (%s)", alert_id, event.event_type)

    async with AsyncSessionLocal() as db:
        try:
            result = await run_analysis(alert_id, None, event, context, db)
        except Exception as exc:
            logger.error("AI automation engine failed: %s", exc)
            return

    if not result:
        return

    # Update the alert row with AI text summary
    async with AsyncSessionLocal() as db:
        try:
            alert = await db.get(Alert, alert_id)
            if alert:
                alert.ai_analysis = (
                    f"Summary: {result.summary}\n"
                    f"Probable cause: {result.probable_cause}\n"
                    f"Recommended action: {result.recommended_action}"
                )
                if result.recommended_action:
                    alert.recommended_action = result.recommended_action
                await db.commit()
        except Exception as exc:
            await db.rollback()
            logger.error("Failed to update alert with AI analysis: %s", exc)

    # Broadcast AI analysis to dashboard
    await ws_manager.broadcast({
        "type": "ai_analysis",
        "data": {
            "alert_id": str(alert_id),
            "event_type": event.event_type,
            "device_name": event.device_name,
            "location": event.location,
            "source_system": event.source_system,
            **result.to_dict(),
        },
    })

    # Send email if AI recommends it and log the outcome
    if result.should_email_manager and result.email_subject:
        settings = get_settings()
        recipient = settings.building_manager_email
        import re as _re
        plain_fallback = _re.sub(r"<[^>]+>", "", result.email_body).strip()
        sent = await send_alert_email(
            subject=result.email_subject,
            body=plain_fallback or result.email_body,
            html_body=result.email_body if "<" in result.email_body else None,
        )
        async with AsyncSessionLocal() as db:
            await log_email(
                alert_id=alert_id,
                recipient=recipient,
                subject=result.email_subject,
                body=result.email_body,
                sent=sent,
                send_method="smtp" if settings.smtp_host else "preview",
                db=db,
            )


async def start() -> None:
    global _task
    _task = asyncio.create_task(_process_loop(), name="event-processor")
    logger.info("Event processor task created")


async def stop() -> None:
    global _task
    if _task:
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass
    logger.info("Event processor stopped")
