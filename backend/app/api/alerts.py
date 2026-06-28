from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.alert import Alert
from app.schemas import AlertAcknowledge, AlertOut

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _to_out(a: Alert) -> AlertOut:
    return AlertOut(
        id=str(a.id),
        event_id=str(a.event_id) if a.event_id else None,
        source_system=a.source_system,
        device_name=a.device_name,
        location=a.location,
        severity=a.severity,
        status=a.status,
        event_type=a.event_type,
        summary=a.summary,
        recommended_action=a.recommended_action,
        ai_analysis=a.ai_analysis,
        created_at=a.created_at,
        resolved_at=a.resolved_at,
    )


@router.get("", response_model=List[AlertOut])
async def list_alerts(
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    status: Optional[str] = None,
    severity: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(Alert).order_by(desc(Alert.created_at))
    if status:
        q = q.where(Alert.status == status)
    if severity:
        q = q.where(Alert.severity == severity)
    result = await db.execute(q.offset(offset).limit(limit))
    return [_to_out(a) for a in result.scalars().all()]


@router.get("/open", response_model=List[AlertOut])
async def open_alerts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Alert)
        .where(Alert.status == "open")
        .order_by(desc(Alert.created_at))
        .limit(100)
    )
    return [_to_out(a) for a in result.scalars().all()]


@router.get("/stats")
async def alert_stats(db: AsyncSession = Depends(get_db)):
    open_count = await db.scalar(
        select(func.count(Alert.id)).where(Alert.status == "open")
    )
    critical = await db.scalar(
        select(func.count(Alert.id)).where(Alert.status == "open", Alert.severity == "critical")
    )
    warning = await db.scalar(
        select(func.count(Alert.id)).where(Alert.status == "open", Alert.severity == "warning")
    )
    return {"open": open_count, "critical": critical, "warning": warning}


@router.post("/{alert_id}/acknowledge", response_model=AlertOut)
async def acknowledge_alert(
    alert_id: UUID,
    body: AlertAcknowledge,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    alert = await db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = "acknowledged"
    alert.acknowledged_at = datetime.now(timezone.utc)
    if body.assigned_to:
        alert.assigned_to = body.assigned_to
    await db.commit()
    await db.refresh(alert)

    # Send acknowledgement email for critical and warning alerts
    if alert.severity in ("critical", "warning"):
        background_tasks.add_task(
            _send_ack_email,
            severity=alert.severity,
            summary=alert.summary,
            device_name=alert.device_name,
            location=alert.location,
            source_system=alert.source_system,
            recommended_action=alert.recommended_action or "",
            assigned_to=body.assigned_to or "Operations Team",
        )

    return _to_out(alert)


@router.post("/{alert_id}/resolve", response_model=AlertOut)
async def resolve_alert(alert_id: UUID, db: AsyncSession = Depends(get_db)):
    alert = await db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = "resolved"
    alert.resolved_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(alert)
    return _to_out(alert)


async def _send_ack_email(
    severity: str,
    summary: str,
    device_name: str,
    location: str,
    source_system: str,
    recommended_action: str,
    assigned_to: str,
) -> None:
    from app.config import get_settings
    from app.services.email_service import send_alert_email

    settings = get_settings()
    is_critical = severity == "critical"
    emoji = "🚨" if is_critical else "⚠️"
    subject = f"{emoji} Alert Acknowledged: {summary[:60]}"
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    severity_color = "#dc2626" if is_critical else "#d97706"
    severity_bg = "#fef2f2" if is_critical else "#fffbeb"
    severity_border = "#fca5a5" if is_critical else "#fcd34d"

    plain_body = (
        f"Building Operation Platform — Alert Acknowledged\n"
        f"{'=' * 50}\n\n"
        f"Severity:    {severity.upper()}\n"
        f"System:      {source_system}\n"
        f"Device:      {device_name}\n"
        f"Location:    {location}\n\n"
        f"Issue:\n{summary}\n\n"
        f"Recommended Action:\n{recommended_action or 'Follow standard operating procedure.'}\n\n"
        f"Acknowledged by: {assigned_to}\n"
        f"Time: {timestamp}\n\n"
        f"—\nBuilding Operation Platform\n{settings.building_manager_email}"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:32px 16px;">
    <tr><td align="center">
      <table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;">

        <!-- Header -->
        <tr><td style="background:#0f172a;border-radius:12px 12px 0 0;padding:28px 32px;">
          <p style="margin:0;font-size:12px;color:#94a3b8;text-transform:uppercase;letter-spacing:1px;">Building Operation Platform</p>
          <h1 style="margin:8px 0 0;font-size:22px;color:#f8fafc;font-weight:700;">Alert Acknowledged</h1>
        </td></tr>

        <!-- Severity badge -->
        <tr><td style="background:{severity_bg};border-left:4px solid {severity_color};border-right:4px solid {severity_border};padding:16px 32px;">
          <span style="display:inline-block;background:{severity_color};color:#fff;font-size:11px;font-weight:700;letter-spacing:1px;padding:4px 12px;border-radius:99px;text-transform:uppercase;">{severity}</span>
          <p style="margin:10px 0 0;font-size:15px;color:#1e293b;font-weight:500;line-height:1.5;">{summary}</p>
        </td></tr>

        <!-- Details grid -->
        <tr><td style="background:#ffffff;padding:24px 32px;">
          <table width="100%" cellpadding="0" cellspacing="0">
            <tr>
              <td style="padding:8px 0;width:40%;">
                <p style="margin:0;font-size:11px;text-transform:uppercase;letter-spacing:0.5px;color:#94a3b8;font-weight:600;">System</p>
                <p style="margin:4px 0 0;font-size:14px;color:#1e293b;font-weight:500;">{source_system}</p>
              </td>
              <td style="padding:8px 0;width:60%;">
                <p style="margin:0;font-size:11px;text-transform:uppercase;letter-spacing:0.5px;color:#94a3b8;font-weight:600;">Device</p>
                <p style="margin:4px 0 0;font-size:14px;color:#1e293b;font-weight:500;">{device_name}</p>
              </td>
            </tr>
            <tr>
              <td colspan="2" style="padding:8px 0;">
                <p style="margin:0;font-size:11px;text-transform:uppercase;letter-spacing:0.5px;color:#94a3b8;font-weight:600;">Location</p>
                <p style="margin:4px 0 0;font-size:14px;color:#1e293b;font-weight:500;">📍 {location}</p>
              </td>
            </tr>
          </table>
        </td></tr>

        <!-- Recommended action -->
        <tr><td style="background:#f0fdf4;border-left:4px solid #22c55e;padding:20px 32px;">
          <p style="margin:0;font-size:11px;text-transform:uppercase;letter-spacing:0.5px;color:#15803d;font-weight:700;">Recommended Action</p>
          <p style="margin:8px 0 0;font-size:14px;color:#166534;line-height:1.6;">{recommended_action or "Follow standard operating procedure."}</p>
        </td></tr>

        <!-- Footer -->
        <tr><td style="background:#f8fafc;border-radius:0 0 12px 12px;padding:20px 32px;border-top:1px solid #e2e8f0;">
          <table width="100%" cellpadding="0" cellspacing="0">
            <tr>
              <td>
                <p style="margin:0;font-size:12px;color:#64748b;">Acknowledged by <strong style="color:#334155;">{assigned_to}</strong></p>
                <p style="margin:4px 0 0;font-size:12px;color:#94a3b8;">{timestamp}</p>
              </td>
              <td align="right">
                <p style="margin:0;font-size:11px;color:#cbd5e1;">Building Operation Platform</p>
              </td>
            </tr>
          </table>
        </td></tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""

    await send_alert_email(subject=subject, body=plain_body, html_body=html_body)
