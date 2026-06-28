"""Report service — generates daily AI-powered building operation reports."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert
from app.models.device import Device
from app.models.event import Event
from app.models.report import Report
from app.services.ai_analysis_service import ai_service

logger = logging.getLogger(__name__)


async def generate_daily_report(db: AsyncSession) -> Report:
    now = datetime.now(timezone.utc)
    period_start = now - timedelta(hours=24)

    # Event counts
    event_rows = await db.execute(
        select(Event.severity, func.count(Event.id).label("cnt"))
        .where(Event.timestamp >= period_start)
        .group_by(Event.severity)
    )
    event_counts: Dict[str, int] = {row.severity: row.cnt for row in event_rows}
    total_events = sum(event_counts.values())

    # Alert counts
    alert_rows = await db.execute(
        select(Alert.severity, func.count(Alert.id).label("cnt"))
        .where(Alert.created_at >= period_start)
        .group_by(Alert.severity)
    )
    alert_counts: Dict[str, int] = {row.severity: row.cnt for row in alert_rows}

    # Device stats
    device_rows = await db.execute(
        select(Device.status, func.count(Device.id).label("cnt"))
        .group_by(Device.status)
    )
    device_counts: Dict[str, int] = {row.status: row.cnt for row in device_rows}
    devices_total = sum(device_counts.values())
    devices_online = device_counts.get("online", 0)

    # Top alerts for context
    top_alerts_result = await db.execute(
        select(Alert)
        .where(Alert.created_at >= period_start)
        .order_by(Alert.created_at.desc())
        .limit(10)
    )
    top_alerts: List[Dict[str, Any]] = [
        {
            "severity": a.severity,
            "summary": a.summary,
            "source_system": a.source_system,
            "device_name": a.device_name,
            "location": a.location,
        }
        for a in top_alerts_result.scalars().all()
    ]

    stats = {
        "total_events": total_events,
        "critical_alerts": alert_counts.get("critical", 0),
        "warning_alerts": alert_counts.get("warning", 0),
        "info_events": event_counts.get("info", 0),
        "devices_total": devices_total,
        "devices_online": devices_online,
    }

    # AI narrative
    ai_summary = await ai_service.generate_daily_summary(stats, top_alerts)
    fallback_summary = (
        f"Processed {total_events} events. "
        f"{alert_counts.get('critical', 0)} critical, "
        f"{alert_counts.get('warning', 0)} warning alerts. "
        f"{devices_online}/{devices_total} devices online."
    )

    health_score = max(
        0,
        100 - alert_counts.get("critical", 0) * 20 - alert_counts.get("warning", 0) * 5,
    )

    report = Report(
        id=uuid.uuid4(),
        report_type="daily",
        title=f"Daily Building Operations Report — {now.strftime('%B %d, %Y')}",
        summary=ai_summary or fallback_summary,
        content={
            "period_start": period_start.isoformat(),
            "period_end": now.isoformat(),
            "stats": stats,
            "health_score": health_score,
            "alert_breakdown": alert_counts,
            "event_breakdown": event_counts,
            "device_status": device_counts,
            "top_alerts": top_alerts,
        },
        period_start=period_start,
        period_end=now,
    )
    db.add(report)
    await db.commit()
    logger.info("Daily report generated: %s", report.title)
    return report
