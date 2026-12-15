from __future__ import annotations

from quadruped_sim.robot_manager import RobotManager


class ManualController:
    def __init__(self, manager: RobotManager) -> None:
        self.manager = manager
        self.active_robot_id: str | None = None

    def take_control(self, robot_id: str) -> dict[str, object]:
        robot = self.manager.get(robot_id)
        robot.manual = True
        self.active_robot_id = robot_id
        return robot.telemetry()

    def release(self, robot_id: str) -> dict[str, object]:
        robot = self.manager.get(robot_id)
        robot.manual = False
        if self.active_robot_id == robot_id:
            self.active_robot_id = None
        return robot.telemetry()

    def keyboard(self, robot_id: str, key: str, dt: float, environment: object) -> dict[str, object]:
        robot = self.manager.get(robot_id)
        robot.manual_move(key, dt, environment)
        return robot.telemetry()
