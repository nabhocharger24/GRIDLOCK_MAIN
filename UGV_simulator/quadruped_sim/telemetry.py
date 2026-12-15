from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from quadruped_sim.robot_manager import RobotManager


class TelemetryHub:
    def __init__(self, manager: RobotManager) -> None:
        self.manager = manager
        self._subscribers: set[asyncio.Queue[dict[str, object]]] = set()

    async def subscribe(self) -> AsyncIterator[dict[str, object]]:
        queue: asyncio.Queue[dict[str, object]] = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers.discard(queue)

    def broadcast(self) -> None:
        for robot in self.manager.all():
            payload = robot.telemetry()
            for queue in list(self._subscribers):
                if not queue.full():
                    queue.put_nowait(payload)
