from __future__ import annotations

from pydantic import BaseModel, Field


class CommandRequest(BaseModel):
    cmd: str | None = None
    command: str | None = None
    mode: int | None = None
    value: int | None = None

    def as_raw(self) -> str:
        if self.cmd:
            return self.cmd
        if self.command == "w" and self.mode is not None and self.value is not None:
            return f"w {self.mode} {self.value}"
        raise ValueError("Use either {'cmd':'w 1 5'} or {'command':'w','mode':1,'value':5}")


class QueueRequest(BaseModel):
    commands: list[str]


class SpawnRobotRequest(BaseModel):
    robot_id: str | None = None
    name: str | None = None
    x: float = 5.0
    y: float = 5.0


class ManualKeyboardRequest(BaseModel):
    robot_id: str
    key: str
    dt: float = 0.2


class ManualControlRequest(BaseModel):
    robot_id: str


class EnvironmentObjectRequest(BaseModel):
    x: float
    y: float
    radius: float = 1.0
    height: float = 0.0
    data: dict[str, object] = Field(default_factory=dict)


class RemoveObjectRequest(BaseModel):
    object_id: str


class RoughTerrainRequest(BaseModel):
    x: int
    y: int
    radius: int = 1


class SimulationSpeedRequest(BaseModel):
    speed: float = Field(gt=0, le=20)


class MissionLoadRequest(BaseModel):
    mission: dict[str, object] = Field(default_factory=dict)
