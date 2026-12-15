from __future__ import annotations

from typing import Any


class EnvironmentMarkerPublisher:
    def __init__(self, node: Any) -> None:
        from visualization_msgs.msg import Marker, MarkerArray

        self.node = node
        self.Marker = Marker
        self.MarkerArray = MarkerArray
        self.publisher = node.create_publisher(MarkerArray, "/environment/markers", 1)
        self.robot_text_publisher = node.create_publisher(MarkerArray, "/robots/text_markers", 1)

    def publish(self, environment: dict[str, object]) -> None:
        array = self.MarkerArray()
        marker_id = 0
        for obj in environment.get("objects", []):
            if not isinstance(obj, dict):
                continue
            marker = self.Marker()
            marker.header.frame_id = "map"
            marker.header.stamp = self.node.get_clock().now().to_msg()
            marker.ns = "environment"
            marker.id = marker_id
            marker_id += 1
            marker.type = self.Marker.CYLINDER
            marker.action = self.Marker.ADD
            marker.pose.position.x = float(obj.get("x", 0))
            marker.pose.position.y = float(obj.get("y", 0))
            marker.pose.position.z = float(obj.get("height", 0)) / 2.0
            radius = float(obj.get("radius", 1))
            marker.scale.x = radius * 2.0
            marker.scale.y = radius * 2.0
            marker.scale.z = max(0.2, float(obj.get("height", 1)))
            kind = str(obj.get("kind", "object"))
            if kind == "tree":
                marker.color.g = 0.8
            elif kind == "hill":
                marker.color.r = 0.7
                marker.color.g = 0.55
            else:
                marker.color.r = marker.color.g = marker.color.b = 0.5
            marker.color.a = 0.75
            array.markers.append(marker)
        self.publisher.publish(array)

    def publish_robot_text(self, robot_cache: dict[str, dict[str, object]]) -> None:
        array = self.MarkerArray()
        marker_id = 0
        for robot_id, telemetry in robot_cache.items():
            marker = self.Marker()
            marker.header.frame_id = "map"
            marker.header.stamp = self.node.get_clock().now().to_msg()
            marker.ns = "robot_text"
            marker.id = marker_id
            marker_id += 1
            marker.type = self.Marker.TEXT_VIEW_FACING
            marker.action = self.Marker.ADD
            pos = telemetry.get("position", [0, 0])
            if isinstance(pos, list) and len(pos) >= 2:
                marker.pose.position.x = float(pos[0])
                marker.pose.position.y = float(pos[1])
            marker.pose.position.z = 1.0
            marker.scale.z = 0.35
            marker.color.r = marker.color.g = marker.color.b = marker.color.a = 1.0
            marker.text = f"{robot_id}\\n{telemetry.get('battery')}% {telemetry.get('mission')} {telemetry.get('state')}"
            array.markers.append(marker)
        self.robot_text_publisher.publish(array)
