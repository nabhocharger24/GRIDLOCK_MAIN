from __future__ import annotations

from typing import Any


class ActionServerPlaceholders:
    """Phase-1 hook for mission actions.

    Custom ROS actions require generated interface packages. The bridge keeps this
    module isolated so Patrol, Explore, GoTo, FollowLeader, and ReturnHome action
    definitions can be added without touching simulator code.
    """

    def __init__(self, node: Any, adapter: Any) -> None:
        self.node = node
        self.adapter = adapter

    def cancel_current(self) -> dict[str, object]:
        return self.adapter.cancel_mission()
