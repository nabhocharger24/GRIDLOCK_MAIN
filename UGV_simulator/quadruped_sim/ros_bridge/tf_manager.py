from __future__ import annotations

import math
from typing import Any


class TfManager:
    def __init__(self, node: Any) -> None:
        from geometry_msgs.msg import TransformStamped
        from tf2_ros import TransformBroadcaster

        self.node = node
        self.TransformStamped = TransformStamped
        self.broadcaster = TransformBroadcaster(node)

    def publish(self, robot_cache: dict[str, dict[str, object]]) -> None:
        transforms = []
        for robot_id, telemetry in robot_cache.items():
            transforms.append(self._transform("map", robot_id, telemetry))
            transforms.append(self._static_child(robot_id, f"{robot_id}/body"))
            for leg in ["front_left_leg", "front_right_leg", "rear_left_leg", "rear_right_leg"]:
                transforms.append(self._static_child(f"{robot_id}/body", f"{robot_id}/{leg}"))
        if transforms:
            self.broadcaster.sendTransform(transforms)

    def _transform(self, parent: str, child: str, telemetry: dict[str, object]) -> Any:
        msg = self.TransformStamped()
        msg.header.stamp = self.node.get_clock().now().to_msg()
        msg.header.frame_id = parent
        msg.child_frame_id = child
        pos = telemetry.get("position", [0.0, 0.0])
        if isinstance(pos, list) and len(pos) >= 2:
            msg.transform.translation.x = float(pos[0])
            msg.transform.translation.y = float(pos[1])
        heading = math.radians(float(telemetry.get("heading", 0.0)))
        msg.transform.rotation.z = math.sin(heading / 2.0)
        msg.transform.rotation.w = math.cos(heading / 2.0)
        return msg

    def _static_child(self, parent: str, child: str) -> Any:
        msg = self.TransformStamped()
        msg.header.stamp = self.node.get_clock().now().to_msg()
        msg.header.frame_id = parent
        msg.child_frame_id = child
        msg.transform.rotation.w = 1.0
        return msg
