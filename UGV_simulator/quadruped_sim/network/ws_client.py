from __future__ import annotations

from collections.abc import Callable
import asyncio
import json
import logging
import threading


logger = logging.getLogger("gui")


class WebSocketTelemetryClient:
    def __init__(self, ws_url: str, on_message: Callable[[dict[str, object]], None], on_status: Callable[[str], None] | None = None) -> None:
        self.ws_url = ws_url
        self.on_message = on_message
        self.on_status = on_status
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=lambda: asyncio.run(self._run()), daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    async def _run(self) -> None:
        try:
            import websockets  # type: ignore
        except ImportError:
            if self.on_status:
                self.on_status("websockets package unavailable; live API telemetry disabled")
            return
        while not self._stop.is_set():
            try:
                if self.on_status:
                    self.on_status("connecting websocket")
                async with websockets.connect(self.ws_url, open_timeout=5) as ws:
                    logger.info("websocket connected %s", self.ws_url)
                    if self.on_status:
                        self.on_status("websocket connected")
                    while not self._stop.is_set():
                        payload = await asyncio.wait_for(ws.recv(), timeout=10)
                        self.on_message(json.loads(payload))
            except Exception as exc:
                if self._stop.is_set():
                    return
                logger.warning("websocket reconnecting after error: %s", exc)
                if self.on_status:
                    self.on_status(f"websocket reconnecting: {exc}")
                await asyncio.sleep(2.0)
