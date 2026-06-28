from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.report import Report
from app.services.report_service import generate_daily_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
async def list_reports(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Report).order_by(desc(Report.created_at)).limit(50))
    reports = result.scalars().all()
    return [_serialize(r) for r in reports]


@router.get("/{report_id}")
async def get_report(report_id: str, db: AsyncSession = Depends(get_db)):
    import uuid
    result = await db.execute(select(Report).where(Report.id == uuid.UUID(report_id)))
    report = result.scalar_one_or_none()
    if not report:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Report not found")
    return _serialize(report)


@router.post("/generate")
async def generate_report(db: AsyncSession = Depends(get_db)):
    """Manually trigger a daily report (also runs automatically at midnight)."""
    report = await generate_daily_report(db)
    return _serialize(report)


def _serialize(r: Report) -> dict:
    return {
        "id": str(r.id),
        "report_type": r.report_type,
        "title": r.title,
        "summary": r.summary,
        "content": r.content,
        "period_start": r.period_start.isoformat() if r.period_start else None,
        "period_end": r.period_end.isoformat() if r.period_end else None,
        "created_at": r.created_at.isoformat(),
    }
