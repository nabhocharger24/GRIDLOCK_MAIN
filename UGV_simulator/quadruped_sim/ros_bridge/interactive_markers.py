from __future__ import annotations

import logging
from typing import Any


logger = logging.getLogger("ros_bridge")


class TerrainInteractiveMarkers:
    """RViz interactive marker hooks for frontend editing commands."""

    def __init__(self, node: Any, adapter: Any) -> None:
        self.node = node
        self.adapter = adapter
        self.server: Any | None = None
        try:
            from interactive_markers.interactive_marker_server import InteractiveMarkerServer
            from visualization_msgs.msg import InteractiveMarker, InteractiveMarkerControl, Marker
        except Exception as exc:
            logger.warning("interactive_markers unavailable; RViz editing controls disabled: %s", exc)
            return
        self.InteractiveMarker = InteractiveMarker
        self.InteractiveMarkerControl = InteractiveMarkerControl
        self.Marker = Marker
        self.server = InteractiveMarkerServer(node, "quadruped_environment_editor")
        self._make_add_object_marker()
        self.server.applyChanges()

    def _make_add_object_marker(self) -> None:
        marker = self.InteractiveMarker()
        marker.header.frame_id = "map"
        marker.name = "add_tree_here"
        marker.description = "Move then use /sim/command to add/edit objects"
        marker.pose.position.x = 2.0
        marker.pose.position.y = 2.0
        marker.scale = 1.0
        control = self.InteractiveMarkerControl()
        control.interaction_mode = self.InteractiveMarkerControl.MOVE_PLANE
        control.always_visible = True
        visual = self.Marker()
        visual.type = self.Marker.SPHERE
        visual.scale.x = visual.scale.y = visual.scale.z = 0.4
        visual.color.g = 1.0
        visual.color.a = 0.8
        control.markers.append(visual)
        marker.controls.append(control)
        try:
            self.server.insert(marker, self._feedback)
        except TypeError:
            self.server.insert(marker)
            if hasattr(self.server, "setCallback"):
                self.server.setCallback(marker.name, self._feedback)

    def _feedback(self, feedback: Any) -> None:
        if feedback.event_type == feedback.POSE_UPDATE:
            self.node.get_logger().info(
                f"interactive marker moved to x={feedback.pose.position.x:.2f} y={feedback.pose.position.y:.2f}"
            )
