from __future__ import annotations

from quadruped_sim.api_client import ApiClient
from quadruped_sim.network.ws_client import WebSocketTelemetryClient

from .base import SimulatorAdapter


class ApiSimulatorAdapter(SimulatorAdapter):
    mode_name = "api"

    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.client = ApiClient(self.base_url)
        self.robots_cache: dict[str, dict[str, object]] = {}
        self.ws = WebSocketTelemetryClient(self.base_url.replace("http", "ws") + "/ws", self._handle_telemetry)

    def _handle_telemetry(self, payload: dict[str, object]) -> None:
        robot_id = str(payload.get("robot_id", ""))
        if robot_id:
            self.robots_cache[robot_id] = payload
        if self.telemetry_callback:
            self.telemetry_callback(payload)

    def connect(self) -> None:
        self.client.post("/simulation/start")
        self.ws.start()

    def disconnect(self) -> None:
        self.ws.stop()

    def list_robots(self) -> list[dict[str, object]]:
        result = self.client.get("/robots")
        assert isinstance(result, list)
        return result

    def spawn_robot(self) -> dict[str, object]:
        return self.client.post("/robots", {})

    def delete_robot(self, robot_id: str) -> dict[str, object]:
        return self.client.delete(f"/robot/{robot_id}")

    def send_command(self, robot_id: str, cmd: str) -> dict[str, object]:
        return self.client.post(f"/robot/{robot_id}/command", {"cmd": cmd.strip()})

    def queue_commands(self, robot_id: str, commands: list[str]) -> dict[str, object]:
        return self.client.post(f"/robot/{robot_id}/queue", {"commands": commands})

    def manual_mode(self, robot_id: str) -> dict[str, object]:
        return self.client.post(f"/robot/{robot_id}/manual")

    def autonomous_mode(self, robot_id: str) -> dict[str, object]:
        return self.client.post(f"/robot/{robot_id}/autonomous")

    def calibrate(self, robot_id: str) -> dict[str, object]:
        return self.client.post(f"/robot/{robot_id}/calibrate")

    def reset(self, robot_id: str) -> dict[str, object]:
        return self.client.post(f"/robot/{robot_id}/reset")

    def emergency_stop(self, robot_id: str) -> dict[str, object]:
        return self.client.post(f"/robot/{robot_id}/emergency_stop")

    def load_mission(self, mission: dict[str, object]) -> dict[str, object]:
        return self.client.post("/mission/load", {"mission": mission})

    def start_mission(self) -> dict[str, object]:
        return self.client.post("/mission/start")

    def pause_mission(self) -> dict[str, object]:
        return self.client.post("/mission/pause")

    def resume_mission(self) -> dict[str, object]:
        return self.client.post("/mission/resume")

    def cancel_mission(self) -> dict[str, object]:
        return self.client.post("/mission/cancel")

    def mission_status(self) -> dict[str, object]:
        result = self.client.get("/mission/status")
        assert isinstance(result, dict)
        return result

    def start_swarm(self) -> dict[str, object]:
        return self.client.post("/swarm/start")

    def stop_swarm(self) -> dict[str, object]:
        return self.client.post("/swarm/stop")

    def patrol(self) -> dict[str, object]:
        return self.client.post("/swarm/patrol")

    def explore(self) -> dict[str, object]:
        return self.client.post("/swarm/explore")

    def follow_leader(self) -> dict[str, object]:
        return self.client.post("/swarm/follow_leader")

    def scatter(self) -> dict[str, object]:
        return self.client.post("/swarm/scatter")

    def regroup(self) -> dict[str, object]:
        return self.client.post("/swarm/regroup")

    def return_home(self) -> dict[str, object]:
        return self.client.post("/swarm/return_home")

    def add_tree(self, x: float, y: float) -> dict[str, object]:
        return self.client.post("/environment/add_tree", {"x": x, "y": y})

    def add_rock(self, x: float, y: float) -> dict[str, object]:
        return self.client.post("/environment/add_rock", {"x": x, "y": y})

    def add_building(self, x: float, y: float) -> dict[str, object]:
        return self.client.post("/environment/add_building", {"x": x, "y": y, "radius": 2})

    def add_hill(self, x: float, y: float) -> dict[str, object]:
        return self.client.post("/environment/add_hill", {"x": x, "y": y, "radius": 4, "height": 8})

    def add_rough_terrain(self, x: int, y: int) -> dict[str, object]:
        return self.client.post("/environment/add_rough_terrain", {"x": x, "y": y, "radius": 2})

    def remove_object(self, object_id: str) -> dict[str, object]:
        return self.client.post("/environment/remove_object", {"object_id": object_id})

    def reset_environment(self) -> dict[str, object]:
        return self.client.post("/environment/reset")

    def environment_state(self) -> dict[str, object]:
        result = self.client.get("/environment/state")
        assert isinstance(result, dict)
        return result

    def start_simulation(self) -> dict[str, object]:
        return self.client.post("/simulation/start")

    def pause_simulation(self) -> dict[str, object]:
        return self.client.post("/simulation/pause")

    def resume_simulation(self) -> dict[str, object]:
        return self.client.post("/simulation/resume")

    def reset_simulation(self) -> dict[str, object]:
        return self.client.post("/simulation/reset")

    def change_speed(self, speed: float) -> dict[str, object]:
        return self.client.post("/simulation/speed", {"speed": speed})

    def simulation_state(self) -> dict[str, object]:
        result = self.client.get("/simulation/state")
        assert isinstance(result, dict)
        return result

    def manual_keyboard(self, robot_id: str, key: str) -> dict[str, object]:
        return self.client.post("/manual/keyboard", {"robot_id": robot_id, "key": key})

    def joystick(self, data: dict[str, object]) -> dict[str, object]:
        return self.client.post("/manual/joystick", data)

    def body_pose(self, data: dict[str, object]) -> dict[str, object]:
        return self.client.post("/manual/body_pose", data)

    def get_robot(self, robot_id: str) -> dict[str, object]:
        result = self.client.get(f"/robot/{robot_id}")
        assert isinstance(result, dict)
        return result

    def get_status(self, robot_id: str) -> dict[str, object]:
        result = self.client.get(f"/robot/{robot_id}/status")
        assert isinstance(result, dict)
        return result

    def get_battery(self, robot_id: str) -> dict[str, object]:
        result = self.client.get(f"/robot/{robot_id}/battery")
        assert isinstance(result, dict)
        return result

    def get_sensors(self, robot_id: str) -> dict[str, object]:
        result = self.client.get(f"/robot/{robot_id}/sensors")
        assert isinstance(result, dict)
        return result

    def get_telemetry(self, robot_id: str) -> dict[str, object]:
        return self.robots_cache.get(robot_id) or self.get_robot(robot_id)
