from __future__ import annotations

from quadruped_sim.arduino_bridge import ArduinoBridge
from quadruped_sim.robot import Robot


class RobotManager:
    def __init__(self, bridge: ArduinoBridge) -> None:
        self.bridge = bridge
        self.robots: dict[str, Robot] = {}
        self.selected_robot_id: str | None = None
        self._next_index = 1

    def spawn(self, robot_id: str | None = None, name: str | None = None, x: float = 5.0, y: float = 5.0) -> Robot:
        rid = robot_id or f"quad_{self._next_index:02d}"
        self._next_index += 1
        robot = Robot(rid, name or rid, x=x, y=y, home=(x, y))
        self.robots[rid] = robot
        self.selected_robot_id = rid
        return robot

    def delete(self, robot_id: str) -> bool:
        existed = self.robots.pop(robot_id, None) is not None
        if self.selected_robot_id == robot_id:
            self.selected_robot_id = next(iter(self.robots), None)
        return existed

    def get(self, robot_id: str) -> Robot:
        if robot_id not in self.robots:
            raise KeyError(robot_id)
        return self.robots[robot_id]

    def all(self) -> list[Robot]:
        return list(self.robots.values())

    def queue_command(self, robot_id: str, raw: str) -> Robot:
        robot = self.get(robot_id)
        robot.queue_command(self.bridge.parse(raw))
        return robot

    def select(self, robot_id: str) -> Robot:
        robot = self.get(robot_id)
        self.selected_robot_id = robot.robot_id
        return robot
