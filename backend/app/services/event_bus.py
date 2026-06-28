"""Redis Streams event bus — single shared instance, initialized at startup."""
from __future__ import annotations

import json
import logging
from typing import AsyncIterator, List, Optional

import redis.asyncio as aioredis

from app.config import get_settings
from app.schemas import UnifiedEvent

logger = logging.getLogger(__name__)

STREAM_RAW = "stream:raw_events"
STREAM_NORMALIZED = "stream:normalized_events"
STREAM_AI_REQUESTS = "stream:ai_analysis_requests"
STREAM_ALERTS = "stream:alerts"

CONSUMER_GROUP_PROCESSOR = "event_processor"
CONSUMER_GROUP_AI = "ai_engine"


class EventBus:
    def __init__(self) -> None:
        self._redis: Optional[aioredis.Redis] = None

    async def connect(self) -> None:
        settings = get_settings()
        self._redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        await self._ensure_streams()
        logger.info("EventBus connected to Redis")

    async def disconnect(self) -> None:
        if self._redis:
            await self._redis.aclose()

    async def _ensure_streams(self) -> None:
        for stream in [STREAM_RAW, STREAM_NORMALIZED, STREAM_ALERTS, STREAM_AI_REQUESTS]:
            try:
                await self._redis.xgroup_create(stream, CONSUMER_GROUP_PROCESSOR, id="0", mkstream=True)
            except Exception:
                pass  # group already exists
        try:
            await self._redis.xgroup_create(STREAM_AI_REQUESTS, CONSUMER_GROUP_AI, id="0", mkstream=True)
        except Exception:
            pass

    async def publish(self, stream: str, event: UnifiedEvent) -> str:
        data = event.model_dump(mode="json")
        msg_id = await self._redis.xadd(stream, {"payload": json.dumps(data)}, maxlen=5000)
        return msg_id

    async def publish_raw(self, event: UnifiedEvent) -> str:
        return await self.publish(STREAM_RAW, event)

    async def publish_normalized(self, event: UnifiedEvent) -> str:
        return await self.publish(STREAM_NORMALIZED, event)

    async def read_pending(
        self,
        stream: str,
        group: str,
        consumer: str,
        count: int = 50,
    ) -> List[UnifiedEvent]:
        try:
            messages = await self._redis.xreadgroup(
                group, consumer, {stream: ">"}, count=count, block=200
            )
        except Exception as exc:
            logger.warning("EventBus read error: %s", exc)
            return []

        events: List[UnifiedEvent] = []
        for _stream, entries in (messages or []):
            for msg_id, fields in entries:
                try:
                    payload = json.loads(fields["payload"])
                    events.append(UnifiedEvent(**payload))
                    await self._redis.xack(stream, group, msg_id)
                except Exception as exc:
                    logger.error("Failed to parse event %s: %s", msg_id, exc)
        return events

    async def read_normalized_events(self, consumer: str = "processor-1", count: int = 50) -> List[UnifiedEvent]:
        return await self.read_pending(STREAM_NORMALIZED, CONSUMER_GROUP_PROCESSOR, consumer, count)

    async def get_recent(self, stream: str, count: int = 100) -> List[UnifiedEvent]:
        try:
            messages = await self._redis.xrevrange(stream, count=count)
        except Exception:
            return []
        events = []
        for _msg_id, fields in messages:
            try:
                events.append(UnifiedEvent(**json.loads(fields["payload"])))
            except Exception:
                pass
        return list(reversed(events))


event_bus = EventBus()
