from __future__ import annotations

import csv
import json
from pathlib import Path


class Recorder:
    def __init__(self) -> None:
        self.records: list[dict[str, object]] = []

    def add(self, telemetry: dict[str, object]) -> None:
        self.records.append(telemetry)

    def save_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.records, indent=2), encoding="utf-8")

    def save_csv(self, path: str | Path) -> None:
        if not self.records:
            Path(path).write_text("", encoding="utf-8")
            return
        with Path(path).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["timestamp", "robot_id", "position", "heading", "battery", "mission", "current_command"])
            writer.writeheader()
            for row in self.records:
                writer.writerow({key: row.get(key) for key in writer.fieldnames})
