"""FastAPI application entry point."""
from __future__ import annotations

import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import init_db
from app.services.event_bus import event_bus

logger = logging.getLogger(__name__)


async def _run_daily_report() -> None:
    from app.database import AsyncSessionLocal
    from app.services.report_service import generate_daily_report

    async with AsyncSessionLocal() as db:
        try:
            await generate_daily_report(db)
        except Exception as exc:
            logger.error("Scheduled daily report failed: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )

    logger.info("Starting Building AI Platform")

    await init_db()
    logger.info("Database initialized")

    await event_bus.connect()
    logger.info("Event bus connected")


    from app.services.action_bus import action_bus
    await action_bus.connect()
    logger.info("Action bus connected")

    from app.workers import connector_worker, event_processor_worker
    await event_processor_worker.start()
    await connector_worker.start_all()

    # APScheduler — daily report + user-defined schedules
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from app.services import scheduling_engine
    scheduler = AsyncIOScheduler()
    scheduler.add_job(_run_daily_report, "cron", hour=0, minute=0)
    scheduler.start()
    await scheduling_engine.start(scheduler)
    logger.info("Scheduler started — daily report + scheduling engine active")

    yield

    logger.info("Shutting down")
    scheduler.shutdown(wait=False)
    from app.workers import connector_worker, event_processor_worker
    from app.services.action_bus import action_bus
    await connector_worker.stop_all()
    await event_processor_worker.stop()
    await event_bus.disconnect()
    await action_bus.disconnect()


settings = get_settings()

app = FastAPI(
    title="Building AI Operations Platform",
    version="1.0.0",
    description="Multi-system building management with AI-driven insights",
    lifespan=lifespan,
    redirect_slashes=False,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.api import devices, events, alerts, reports, settings as settings_api
from app.api.websocket import router as ws_router
from app.api.demo import router as demo_router
from app.api.actions import router as actions_router
from app.api.schedules import router as schedules_router

app.include_router(devices.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(alerts.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(settings_api.router, prefix="/api")
app.include_router(demo_router, prefix="/api")
app.include_router(actions_router, prefix="/api")
app.include_router(schedules_router, prefix="/api")
app.include_router(ws_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    tb = traceback.format_exc()
    frames = traceback.extract_tb(exc.__traceback__)
    location = f"{frames[-1].filename.split('/app/')[-1]}:{frames[-1].lineno}" if frames else ""
    logger.error("Unhandled exception on %s %s\n%s", request.method, request.url.path, tb)
    body: dict = {
        "detail": str(exc),
        "error_type": type(exc).__name__,
    }
    if settings.environment == "development":
        body["traceback"] = tb
        body["location"] = location
    return JSONResponse(status_code=500, content=body)


@app.get("/")
async def root():
    return {"name": "Building AI Operations Platform", "version": "1.0.0", "status": "running"}


@app.get("/health")
async def health():
    return {"status": "ok"}
