from __future__ import annotations

import argparse
import logging
import math
import threading
from typing import Any

from quadruped_sim.adapters import ApiSimulatorAdapter
from quadruped_sim.logging_config import setup_logging

from .publishers import RosPublishers
from .rosbag_manager import RosbagManager
from .rviz_markers import EnvironmentMarkerPublisher
from .services import RosServiceServer
from .subscribers import RosCommandSubscribers
from .tf_manager import TfManager
from .interactive_markers import TerrainInteractiveMarkers


logger = logging.getLogger("ros_bridge")


def ros_available() -> bool:
    try:
        import rclpy  # noqa: F401
    except ImportError:
        return False
    return True


class RosBridge:
    """Optional ROS 2 bridge. The simulator remains the source of truth."""

    def __init__(self, api_url: str = "http://127.0.0.1:8000", node_name: str = "quadruped_sim_bridge") -> None:
        setup_logging()
        self.api_url = api_url
        self.adapter = ApiSimulatorAdapter(api_url)
        self.node_name = node_name
        self.node: Any | None = None
        self.publishers: RosPublishers | None = None
        self.services: RosServiceServer | None = None
        self.subscribers: RosCommandSubscribers | None = None
        self.tf_manager: TfManager | None = None
        self.marker_publisher: EnvironmentMarkerPublisher | None = None
        self.interactive_markers: TerrainInteractiveMarkers | None = None
        self.rosbag = RosbagManager()
        self._last_environment: dict[str, object] = {}

    def start(self) -> int:
        if not ros_available():
            logger.warning("ROS 2 is not installed. Simulator can continue without ROS.")
            print("ROS 2 is not installed. Start the simulator normally; ROS bridge is disabled.")
            return 0
        import rclpy

        rclpy.init()
        self.node = rclpy.create_node(self.node_name)
        self.adapter.connect()
        self.adapter.on_telemetry(self._on_telemetry)
        self.publishers = RosPublishers(self.node)
        self.services = RosServiceServer(self.node, self.adapter)
        self.subscribers = RosCommandSubscribers(self.node, self.adapter)
        self.tf_manager = TfManager(self.node)
        self.marker_publisher = EnvironmentMarkerPublisher(self.node)
        self.interactive_markers = TerrainInteractiveMarkers(self.node, self.adapter)
        self.node.create_timer(0.1, self._publish_fast)
        self.node.create_timer(0.5, self._publish_slow)
        self.node.create_timer(2.0, self._sync_robot_interfaces)
        self._sync_robot_interfaces()
        logger.info("ROS bridge connected to %s", self.api_url)
        try:
            rclpy.spin(self.node)
        finally:
            self.adapter.disconnect()
            self.node.destroy_node()
            rclpy.shutdown()
        return 0

    def _sync_robot_interfaces(self) -> None:
        if not self.node or not self.publishers or not self.services or not self.subscribers:
            return
        try:
            robots = self.adapter.list_robots()
        except Exception as exc:
            logger.warning("could not list simulator robots: %s", exc)
            return
        for robot in robots:
            robot_id = str(robot.get("robot_id", ""))
            if robot_id:
                self.publishers.ensure_robot(robot_id)
                self.services.ensure_robot(robot_id)
                self.subscribers.ensure_robot(robot_id)

    def _on_telemetry(self, payload: dict[str, object]) -> None:
        if self.publishers:
            self.publishers.cache_telemetry(payload)

    def _publish_fast(self) -> None:
        if not self.publishers:
            return
        self.publishers.publish_cached_robot_topics()
        if self.tf_manager:
            self.tf_manager.publish(self.publishers.robot_cache)
        if self.marker_publisher:
            self.marker_publisher.publish_robot_text(self.publishers.robot_cache)

    def _publish_slow(self) -> None:
        if not self.publishers:
            return
        try:
            swarm = self.adapter.client.get("/swarm/status")
            mission = self.adapter.mission_status()
            environment = self.adapter.environment_state()
        except Exception as exc:
            logger.warning("slow ROS publish failed: %s", exc)
            return
        if isinstance(swarm, dict):
            self.publishers.publish_swarm_status(swarm)
        self.publishers.publish_mission(mission)
        self.publishers.publish_environment(environment)
        if self.marker_publisher and environment != self._last_environment:
            self.marker_publisher.publish(environment)
            self._last_environment = environment


def main() -> int:
    parser = argparse.ArgumentParser(description="Optional ROS 2 bridge for the quadruped simulator")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args, _ros_args = parser.parse_known_args()
    return RosBridge(args.api_url).start()


if __name__ == "__main__":
    raise SystemExit(main())
