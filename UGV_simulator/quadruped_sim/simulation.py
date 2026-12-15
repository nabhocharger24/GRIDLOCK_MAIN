from __future__ import annotations

import asyncio
import threading
import time

from quadruped_sim.config import DEFAULT_DT, SIM_HZ
from quadruped_sim.environment import Environment
from quadruped_sim.robot_manager import RobotManager
from quadruped_sim.telemetry import TelemetryHub


class SimulationEngine:
    def __init__(self, manager: RobotManager, environment: Environment, telemetry: TelemetryHub) -> None:
        self.manager = manager
        self.environment = environment
        self.telemetry = telemetry
        self.running = False
        self.paused = False
        self.speed_multiplier = 1.0
        self.tick = 0
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start_background(self) -> None:
        if self._thread and self._thread.is_alive():
            self.running = True
            self.paused = False
            return
        self._stop.clear()
        self.running = True
        self.paused = False
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False
        self._stop.set()

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.running = True
        self.paused = False

    def reset(self) -> None:
        for robot in self.manager.all():
            robot.reset()
        self.tick = 0

    def step(self, dt: float = DEFAULT_DT) -> None:
        if self.paused:
            return
        scaled_dt = dt * self.speed_multiplier
        for robot in self.manager.all():
            robot.update(scaled_dt, self.environment)
        self.tick += 1
        self.telemetry.broadcast()

    def state(self) -> dict[str, object]:
        return {"running": self.running, "paused": self.paused, "speed": self.speed_multiplier, "tick": self.tick, "robots": len(self.manager.robots)}

    def _run_loop(self) -> None:
        interval = 1.0 / SIM_HZ
        while not self._stop.is_set():
            if self.running:
                self.step(interval)
            time.sleep(interval)
