from __future__ import annotations

from typing import Any


class RosCommandSubscribers:
    def __init__(self, node: Any, adapter: Any) -> None:
        from std_msgs.msg import String

        self.node = node
        self.adapter = adapter
        self.String = String
        self.subscriptions: dict[str, Any] = {}
        self.node.create_subscription(self.String, "/sim/command", self._sim_command, 10)

    def ensure_robot(self, robot_id: str) -> None:
        if robot_id in self.subscriptions:
            return

        def callback(msg: Any, rid: str = robot_id) -> None:
            self.adapter.send_command(rid, str(msg.data))

        self.subscriptions[robot_id] = self.node.create_subscription(self.String, f"/{robot_id}/command", callback, 10)

    def _sim_command(self, msg: Any) -> None:
        import json

        try:
            data = json.loads(str(msg.data))
        except json.JSONDecodeError:
            data = {"action": str(msg.data)}
        action = data.get("action")
        robot_id = data.get("robot_id", "quad_01")
        if action == "spawn_robot":
            self.adapter.spawn_robot()
        elif action == "delete_robot":
            self.adapter.delete_robot(str(robot_id))
        elif action == "manual_keyboard":
            self.adapter.manual_keyboard(str(robot_id), str(data.get("key", "w")))
        elif action == "body_pose":
            self.adapter.body_pose(data)
        elif action == "joystick":
            self.adapter.joystick(data)
        elif action == "load_mission":
            self.adapter.load_mission(data.get("mission", {}))
