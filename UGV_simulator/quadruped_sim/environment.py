from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math
import uuid

from quadruped_sim.config import GRID_HEIGHT, GRID_WIDTH
from quadruped_sim.terrain import TerrainCell


@dataclass(slots=True)
class EnvironmentObject:
    object_id: str
    kind: str
    x: float
    y: float
    radius: float = 1.0
    height: float = 0.0
    name: str = ""
    data: dict[str, object] = field(default_factory=dict)


class Environment:
    def __init__(self, width: int = GRID_WIDTH, height: int = GRID_HEIGHT) -> None:
        self.width = width
        self.height = height
        self.grid = [[TerrainCell() for _ in range(width)] for _ in range(height)]
        self.objects: dict[str, EnvironmentObject] = {}

    def reset(self) -> None:
        self.grid = [[TerrainCell() for _ in range(self.width)] for _ in range(self.height)]
        self.objects.clear()

    def add_object(self, kind: str, x: float, y: float, radius: float = 1.0, height: float = 0.0, **data: object) -> EnvironmentObject:
        obj = EnvironmentObject(str(uuid.uuid4())[:8], kind, x, y, radius, height, kind.title(), data)
        self.objects[obj.object_id] = obj
        return obj

    def remove_object(self, object_id: str) -> bool:
        return self.objects.pop(object_id, None) is not None

    def paint_rough(self, x: int, y: int, radius: int = 1) -> None:
        for yy in range(max(0, y - radius), min(self.height, y + radius + 1)):
            for xx in range(max(0, x - radius), min(self.width, x + radius + 1)):
                self.grid[yy][xx].paint("rough")

    def cell_at(self, x: float, y: float) -> TerrainCell:
        cx = min(self.width - 1, max(0, int(x)))
        cy = min(self.height - 1, max(0, int(y)))
        return self.grid[cy][cx]

    def movement_cost_at(self, x: float, y: float) -> float:
        return self.cell_at(x, y).traversal_cost

    def slope_penalty_at(self, x: float, y: float) -> float:
        penalty = 0.0
        for obj in self.objects.values():
            if obj.kind != "hill":
                continue
            d = math.dist((x, y), (obj.x, obj.y))
            if d < obj.radius:
                penalty = max(penalty, min(0.85, obj.height / max(1.0, obj.radius) * (1.0 - d / obj.radius) * 0.1))
        return penalty

    def is_blocked(self, x: float, y: float) -> bool:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return True
        if self.cell_at(x, y).obstacle:
            return True
        return any(obj.kind in {"tree", "rock", "building"} and math.dist((x, y), (obj.x, obj.y)) <= obj.radius for obj in self.objects.values())

    def snapshot(self) -> dict[str, object]:
        rough_cells = []
        for y, row in enumerate(self.grid):
            for x, cell in enumerate(row):
                if cell.terrain_type == "rough":
                    rough_cells.append({"x": x, "y": y, "terrain_type": cell.terrain_type, "traversal_cost": cell.traversal_cost})
        return {
            "width": self.width,
            "height": self.height,
            "objects": [asdict(obj) for obj in self.objects.values()],
            "rough_cells": rough_cells,
        }

    def object_dict(self, obj: EnvironmentObject) -> dict[str, object]:
        return asdict(obj)
