from __future__ import annotations

from dataclasses import dataclass


TERRAIN_DEFAULTS = {
    "grass": (0.0, 0.75, 1.0),
    "sand": (0.0, 0.45, 1.5),
    "mud": (0.0, 0.30, 2.0),
    "gravel": (0.0, 0.65, 1.25),
    "concrete": (0.0, 0.95, 0.8),
    "water": (0.0, 0.10, 4.0),
    "rough": (0.0, 0.35, 2.5),
}


@dataclass(slots=True)
class TerrainCell:
    height: float = 0.0
    friction: float = 0.75
    traversal_cost: float = 1.0
    terrain_type: str = "grass"
    obstacle: bool = False

    def paint(self, terrain_type: str) -> None:
        height, friction, cost = TERRAIN_DEFAULTS.get(terrain_type, TERRAIN_DEFAULTS["grass"])
        self.height = height
        self.friction = friction
        self.traversal_cost = cost
        self.terrain_type = terrain_type
        self.obstacle = terrain_type == "water"
