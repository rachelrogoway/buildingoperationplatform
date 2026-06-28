"""Connector worker — runs all active connectors on their poll intervals."""
from __future__ import annotations

import asyncio
import logging
from typing import List

from app.connectors.base import BaseConnector
from app.connectors.shelly_connector import ShellyConnector
from app.connectors.yolink_connector import YoLinkConnector
from app.connectors.coolautomation_connector import CoolAutomationConnector
from app.services.event_bus import event_bus

logger = logging.getLogger(__name__)

_tasks: List[asyncio.Task] = []
_connectors: List[BaseConnector] = []


async def _run_connector_loop(connector: BaseConnector) -> None:
    logger.info("Starting %s connector loop (interval=%ds)", connector.name, connector.poll_interval)
    while True:
        await connector.run_once()
        await asyncio.sleep(connector.poll_interval)


async def start_all() -> None:
    global _connectors
    _connectors = [
        ShellyConnector(event_bus),
        YoLinkConnector(event_bus),
        CoolAutomationConnector(event_bus),
    ]

    for connector in _connectors:
        await connector.start()

    for connector in _connectors:
        task = asyncio.create_task(
            _run_connector_loop(connector),
            name=f"connector-{connector.name}",
        )
        _tasks.append(task)
        logger.info("Connector task created: %s", connector.name)


async def stop_all() -> None:
    for task in _tasks:
        task.cancel()
    for connector in _connectors:
        await connector.stop()
    _tasks.clear()
    logger.info("All connector tasks stopped")
