from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_platform_settings():
    settings = get_settings()
    return {
        "coolautomation_mode": settings.coolautomation_mode,
        "coolautomation_configured": bool(settings.coolautomation_base_url),
        "yolink_configured": bool(settings.yolink_client_id and settings.yolink_client_secret),
        "shelly_devices": [
            {"name": d.name, "url": d.url, "location": d.location}
            for d in settings.shelly_devices
        ],
        "smtp_configured": bool(settings.smtp_host),
        "openai_configured": bool(settings.openai_api_key),
        "building_manager_email": settings.building_manager_email,
        "environment": settings.environment,
    }
