"""AI worker — dedicated task runner for AI analysis jobs.

Reads from stream:ai_analysis_requests and delegates to AIAutomationEngine.
This worker can be run alongside event_processor_worker or independently.

For the current architecture, AI analysis is triggered inline by event_processor_worker
via asyncio.create_task. This worker provides an alternative path via the event bus
for decoupled, queue-based AI processing — useful when AI workload is heavy or when
isolating AI calls from the event processing loop is preferred.
"""
from __future__ import annotations

import asyncio
import logging

logger = logging.getLogger(__name__)

_task: asyncio.Task | None = None


async def _process_loop() -> None:
    """Consume ai_analysis_requests stream and run analysis via AIAutomationEngine."""
    from app.database import AsyncSessionLocal
    from app.services.event_bus import event_bus

    logger.info("AI worker started — listening on stream:ai_analysis_requests")
    from app.services.event_bus import STREAM_AI_REQUESTS, CONSUMER_GROUP_AI
    consumer_name = "ai-worker-1"

    while True:
        try:
            messages = await event_bus.read_pending(
                stream=STREAM_AI_REQUESTS,
                group=CONSUMER_GROUP_AI,
                consumer=consumer_name,
                count=5,
            )
            for msg in messages:
                await _handle_message(msg)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("AI worker error: %s", exc, exc_info=True)
            await asyncio.sleep(2)
        await asyncio.sleep(0.5)


async def _handle_message(msg: dict) -> None:
    """Process a single AI analysis request from the stream."""
    from app.services.ai_automation_engine import fetch_cross_system_context, run_analysis
    from app.database import AsyncSessionLocal
    from app.schemas import UnifiedEvent

    try:
        event_data = msg.get("event")
        alert_id = msg.get("alert_id")
        event_id = msg.get("event_id")

        if not event_data or not alert_id:
            logger.warning("AI worker received malformed message: %s", msg)
            return

        event = UnifiedEvent(**event_data)

        async with AsyncSessionLocal() as db:
            context = await fetch_cross_system_context(event, db)
            await run_analysis(alert_id, event_id, event, context, db)

    except Exception as exc:
        logger.error("AI worker failed to handle message: %s", exc, exc_info=True)


async def start() -> None:
    global _task
    _task = asyncio.create_task(_process_loop(), name="ai-worker")
    logger.info("AI worker task created")


async def stop() -> None:
    global _task
    if _task:
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass
    logger.info("AI worker stopped")
