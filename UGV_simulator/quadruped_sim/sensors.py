from __future__ import annotations

from quadruped_sim.robot import Robot


def read_sensors(robot: Robot) -> dict[str, object]:
    return robot.sensors()
