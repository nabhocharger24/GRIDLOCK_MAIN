from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable


TelemetryCallback = Callable[[dict[str, object]], None]


class SimulatorAdapter(ABC):
    """Common client-facing interface for simulator control."""

    mode_name = "base"

    def __init__(self) -> None:
        self.telemetry_callback: TelemetryCallback | None = None

    def on_telemetry(self, callback: TelemetryCallback) -> None:
        self.telemetry_callback = callback

    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def disconnect(self) -> None: ...

    @abstractmethod
    def list_robots(self) -> list[dict[str, object]]: ...

    @abstractmethod
    def spawn_robot(self) -> dict[str, object]: ...

    @abstractmethod
    def delete_robot(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def send_command(self, robot_id: str, cmd: str) -> dict[str, object]: ...

    @abstractmethod
    def queue_commands(self, robot_id: str, commands: list[str]) -> dict[str, object]: ...

    @abstractmethod
    def manual_mode(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def autonomous_mode(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def calibrate(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def reset(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def emergency_stop(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def load_mission(self, mission: dict[str, object]) -> dict[str, object]: ...

    @abstractmethod
    def start_mission(self) -> dict[str, object]: ...

    @abstractmethod
    def pause_mission(self) -> dict[str, object]: ...

    @abstractmethod
    def resume_mission(self) -> dict[str, object]: ...

    @abstractmethod
    def cancel_mission(self) -> dict[str, object]: ...

    @abstractmethod
    def mission_status(self) -> dict[str, object]: ...

    @abstractmethod
    def start_swarm(self) -> dict[str, object]: ...

    @abstractmethod
    def stop_swarm(self) -> dict[str, object]: ...

    @abstractmethod
    def patrol(self) -> dict[str, object]: ...

    @abstractmethod
    def explore(self) -> dict[str, object]: ...

    @abstractmethod
    def follow_leader(self) -> dict[str, object]: ...

    @abstractmethod
    def scatter(self) -> dict[str, object]: ...

    @abstractmethod
    def regroup(self) -> dict[str, object]: ...

    @abstractmethod
    def return_home(self) -> dict[str, object]: ...

    @abstractmethod
    def add_tree(self, x: float, y: float) -> dict[str, object]: ...

    @abstractmethod
    def add_rock(self, x: float, y: float) -> dict[str, object]: ...

    @abstractmethod
    def add_building(self, x: float, y: float) -> dict[str, object]: ...

    @abstractmethod
    def add_hill(self, x: float, y: float) -> dict[str, object]: ...

    @abstractmethod
    def add_rough_terrain(self, x: int, y: int) -> dict[str, object]: ...

    @abstractmethod
    def remove_object(self, object_id: str) -> dict[str, object]: ...

    @abstractmethod
    def reset_environment(self) -> dict[str, object]: ...

    @abstractmethod
    def environment_state(self) -> dict[str, object]: ...

    @abstractmethod
    def start_simulation(self) -> dict[str, object]: ...

    @abstractmethod
    def pause_simulation(self) -> dict[str, object]: ...

    @abstractmethod
    def resume_simulation(self) -> dict[str, object]: ...

    @abstractmethod
    def reset_simulation(self) -> dict[str, object]: ...

    @abstractmethod
    def change_speed(self, speed: float) -> dict[str, object]: ...

    @abstractmethod
    def simulation_state(self) -> dict[str, object]: ...

    @abstractmethod
    def manual_keyboard(self, robot_id: str, key: str) -> dict[str, object]: ...

    @abstractmethod
    def joystick(self, data: dict[str, object]) -> dict[str, object]: ...

    @abstractmethod
    def body_pose(self, data: dict[str, object]) -> dict[str, object]: ...

    @abstractmethod
    def get_robot(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def get_status(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def get_battery(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def get_sensors(self, robot_id: str) -> dict[str, object]: ...

    @abstractmethod
    def get_telemetry(self, robot_id: str) -> dict[str, object]: ...
