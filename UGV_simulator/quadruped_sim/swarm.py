from __future__ import annotations

from quadruped_sim.robot_manager import RobotManager


class SwarmController:
    def __init__(self, manager: RobotManager) -> None:
        self.manager = manager
        self.running = False
        self.mode = "IDLE"

    def set_mode(self, mode: str) -> dict[str, object]:
        self.running = mode not in {"STOPPED", "IDLE"}
        self.mode = mode
        for robot in self.manager.all():
            robot.mission = mode
            robot.manual = False
        return self.status()

    def status(self) -> dict[str, object]:
        return {"running": self.running, "mode": self.mode, "robots": [r.telemetry() for r in self.manager.all()]}
