"""Action Bus — Redis Streams for dispatching device commands and schedule updates.

Streams:
  stream:action_requests    — incoming action commands (relay_on, hvac_off, etc.)
  stream:action_results     — outcomes after execution
  stream:schedule_requests  — create/update/delete schedule requests
  stream:schedule_updates   — schedule state changes broadcast
  stream:automation_actions — AI-suggested actions pending approval
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import redis.asyncio as aioredis

from app.config import get_settings

logger = logging.getLogger(__name__)

STREAM_ACTION_REQUESTS = "stream:action_requests"
STREAM_ACTION_RESULTS = "stream:action_results"
STREAM_SCHEDULE_REQUESTS = "stream:schedule_requests"
STREAM_SCHEDULE_UPDATES = "stream:schedule_updates"
STREAM_AUTOMATION_ACTIONS = "stream:automation_actions"

GROUP_ACTION_EXECUTOR = "action_executor"
GROUP_SCHEDULE_ENGINE = "schedule_engine"


class ActionBus:
    def __init__(self) -> None:
        self._redis: Optional[aioredis.Redis] = None

    async def connect(self) -> None:
        settings = get_settings()
        self._redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        await self._ensure_streams()
        logger.info("ActionBus connected to Redis")

    async def disconnect(self) -> None:
        if self._redis:
            await self._redis.aclose()

    async def _ensure_streams(self) -> None:
        streams = [
            (STREAM_ACTION_REQUESTS, GROUP_ACTION_EXECUTOR),
            (STREAM_ACTION_RESULTS, GROUP_ACTION_EXECUTOR),
            (STREAM_SCHEDULE_REQUESTS, GROUP_SCHEDULE_ENGINE),
            (STREAM_SCHEDULE_UPDATES, GROUP_SCHEDULE_ENGINE),
            (STREAM_AUTOMATION_ACTIONS, GROUP_ACTION_EXECUTOR),
        ]
        for stream, group in streams:
            try:
                await self._redis.xgroup_create(stream, group, id="0", mkstream=True)
            except Exception:
                pass

    async def publish(self, stream: str, payload: Dict[str, Any]) -> str:
        msg_id = await self._redis.xadd(stream, {"payload": json.dumps(payload)}, maxlen=2000)
        return msg_id

    async def publish_action_request(self, action: Dict[str, Any]) -> str:
        return await self.publish(STREAM_ACTION_REQUESTS, action)

    async def publish_action_result(self, result: Dict[str, Any]) -> str:
        return await self.publish(STREAM_ACTION_RESULTS, result)

    async def publish_automation_action(self, action: Dict[str, Any]) -> str:
        """Publish an AI-suggested action pending user approval."""
        return await self.publish(STREAM_AUTOMATION_ACTIONS, action)

    async def publish_schedule_update(self, update: Dict[str, Any]) -> str:
        return await self.publish(STREAM_SCHEDULE_UPDATES, update)

    async def get_recent(self, stream: str, count: int = 50) -> List[Dict[str, Any]]:
        try:
            messages = await self._redis.xrevrange(stream, count=count)
        except Exception:
            return []
        results = []
        for _msg_id, fields in messages:
            try:
                results.append(json.loads(fields["payload"]))
            except Exception:
                pass
        return list(reversed(results))


action_bus = ActionBus()
