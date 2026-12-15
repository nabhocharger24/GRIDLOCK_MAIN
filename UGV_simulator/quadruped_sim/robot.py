from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import math
import time

from quadruped_sim.arduino_bridge import ArduinoBridge, ArduinoCommand
from quadruped_sim.config import BATTERY_DRAIN_IDLE, BATTERY_DRAIN_MOVING, DEFAULT_ROBOT_SPEED, FORWARD_STEP_M, TURN_STEP_DEG


@dataclass(slots=True)
class CommandRuntime:
    command: ArduinoCommand
    elapsed: float = 0.0
    step: int = 0


@dataclass
class Robot:
    robot_id: str
    name: str
    x: float = 5.0
    y: float = 5.0
    heading: float = 0.0
    speed: float = DEFAULT_ROBOT_SPEED
    battery: float = 100.0
    mission: str = "IDLE"
    manual: bool = False
    health: str = "OK"
    status: str = "IDLE"
    current_target: tuple[float, float] | None = None
    servo_values: list[list[float]] = field(default_factory=lambda: [[90.0, 90.0, 90.0] for _ in range(4)])
    home: tuple[float, float] = (5.0, 5.0)
    command_queue: deque[ArduinoCommand] = field(default_factory=deque)
    current: CommandRuntime | None = None
    last_command: str = ""
    temperature_c: float = 32.0

    def queue_command(self, command: ArduinoCommand) -> None:
        self.command_queue.append(command)

    def emergency_stop(self) -> None:
        self.command_queue.clear()
        self.current = None
        self.status = "STOPPED"
        self.speed = 0.0

    def reset(self) -> None:
        self.x, self.y = self.home
        self.heading = 0.0
        self.speed = DEFAULT_ROBOT_SPEED
        self.battery = 100.0
        self.mission = "IDLE"
        self.manual = False
        self.health = "OK"
        self.status = "IDLE"
        self.command_queue.clear()
        self.current = None

    def update(self, dt: float, environment: object) -> None:
        if self.battery <= 0:
            self.status = "DEAD_BATTERY"
            return
        if self.current is None and self.command_queue:
            self.current = CommandRuntime(self.command_queue.popleft())
            self.last_command = self.current.command.raw
            self.status = "MOVING" if self.current.command.mode in {1, 2, 3, 4} else self.current.command.name.upper()
        moving = self.current is not None
        if self.current:
            self._apply_command(dt, environment)
            self.current.elapsed += dt
            self.current.step = min(abs(self.current.command.value), int(self.current.elapsed / max(0.01, self.current.command.duration) * max(1, abs(self.current.command.value))))
            if self.current.elapsed >= self.current.command.duration:
                self.current = None
                self.status = "IDLE" if not self.command_queue else "QUEUED"
        drain = BATTERY_DRAIN_MOVING if moving else BATTERY_DRAIN_IDLE
        if hasattr(environment, "movement_cost_at"):
            drain *= float(environment.movement_cost_at(self.x, self.y))
        self.battery = max(0.0, self.battery - drain * dt)
        self.temperature_c = 32.0 + (100.0 - self.battery) * 0.03

    def manual_move(self, key: str, dt: float, environment: object) -> None:
        self.manual = True
        if key in {"a", "A"}:
            self.heading = (self.heading - 90.0 * dt) % 360
        elif key in {"d", "D"}:
            self.heading = (self.heading + 90.0 * dt) % 360
        elif key in {"q", "Q"}:
            self.heading = (self.heading - 25.0) % 360
        elif key in {"e", "E"}:
            self.heading = (self.heading + 25.0) % 360
        elif key in {"w", "W", "s", "S"}:
            direction = 1.0 if key in {"w", "W"} else -1.0
            self._move_linear(direction * self.speed * dt, environment)
        self.status = "MANUAL"

    def telemetry(self) -> dict[str, object]:
        remaining = 0
        step = 0
        command = None
        if self.current:
            command = self.current.command.raw
            step = self.current.step
            remaining = max(0, abs(self.current.command.value) - step)
        return {
            "timestamp": time.time(),
            "robot_id": self.robot_id,
            "name": self.name,
            "current_command": command,
            "step": step,
            "remaining_steps": remaining,
            "state": self.status,
            "battery": round(self.battery, 2),
            "position": [round(self.x, 3), round(self.y, 3)],
            "heading": round(self.heading, 2),
            "speed": round(self.speed, 3),
            "mission": self.mission,
            "manual": self.manual,
            "health": self.health,
            "sensor_status": self.sensors(),
            "servo_values": self.servo_values,
        }

    def sensors(self) -> dict[str, object]:
        return {
            "gps": {"position": [self.x, self.y], "ok": True},
            "imu": {"heading": self.heading, "ok": True},
            "battery": {"percent": self.battery, "ok": self.battery > 10},
            "camera": "OK",
            "lidar": "OK",
            "temperature_c": round(self.temperature_c, 1),
        }

    def _apply_command(self, dt: float, environment: object) -> None:
        assert self.current is not None
        cmd = self.current.command
        if cmd.mode == 0:
            self.status = "STAND" if cmd.value else "SIT"
            z = 60.0 if cmd.value else 25.0
            self.servo_values = [[90.0, 90.0, z] for _ in range(4)]
        elif cmd.mode in {1, 2}:
            direction = 1.0 if cmd.mode == 1 else -1.0
            self._move_linear(direction * FORWARD_STEP_M / max(0.01, cmd.duration) * dt, environment)
        elif cmd.mode in {3, 4}:
            direction = 1.0 if cmd.mode == 3 else -1.0
            self.heading = (self.heading + direction * TURN_STEP_DEG / max(0.01, cmd.duration) * dt) % 360
        elif cmd.mode in {5, 6}:
            phase = math.sin(self.current.elapsed * 18.0) * 35.0
            self.servo_values[0][2] = 90.0 + phase

    def _move_linear(self, distance: float, environment: object) -> None:
        radians = math.radians(self.heading)
        penalty = float(environment.slope_penalty_at(self.x, self.y)) if hasattr(environment, "slope_penalty_at") else 0.0
        scaled = distance * max(0.15, 1.0 - penalty)
        nx = self.x + math.cos(radians) * scaled
        ny = self.y + math.sin(radians) * scaled
        if not hasattr(environment, "is_blocked") or not environment.is_blocked(nx, ny):
            self.x, self.y = nx, ny
