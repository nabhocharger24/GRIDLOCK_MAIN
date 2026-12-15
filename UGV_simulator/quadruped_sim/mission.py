from __future__ import annotations


class MissionController:
    def __init__(self) -> None:
        self.loaded: dict[str, object] | None = None
        self.status = "IDLE"

    def load(self, mission: dict[str, object]) -> dict[str, object]:
        self.loaded = mission
        self.status = "LOADED"
        return self.snapshot()

    def start(self) -> dict[str, object]:
        self.status = "RUNNING"
        return self.snapshot()

    def pause(self) -> dict[str, object]:
        self.status = "PAUSED"
        return self.snapshot()

    def resume(self) -> dict[str, object]:
        self.status = "RUNNING"
        return self.snapshot()

    def cancel(self) -> dict[str, object]:
        self.status = "CANCELLED"
        return self.snapshot()

    def snapshot(self) -> dict[str, object]:
        return {"status": self.status, "mission": self.loaded}
