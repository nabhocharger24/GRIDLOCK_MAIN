from __future__ import annotations

import json
import math
from typing import Any


class RosPublishers:
    def __init__(self, node: Any) -> None:
        from geometry_msgs.msg import PoseStamped
        from nav_msgs.msg import OccupancyGrid, Path
        from sensor_msgs.msg import BatteryState, Imu, NavSatFix, PointCloud2, LaserScan
        from std_msgs.msg import String

        self.node = node
        self.PoseStamped = PoseStamped
        self.Imu = Imu
        self.NavSatFix = NavSatFix
        self.BatteryState = BatteryState
        self.String = String
        self.Path = Path
        self.OccupancyGrid = OccupancyGrid
        self.PointCloud2 = PointCloud2
        self.LaserScan = LaserScan
        self.robot_cache: dict[str, dict[str, object]] = {}
        self.path_cache: dict[str, Any] = {}
        self.robot_publishers: dict[str, dict[str, Any]] = {}
        self.swarm_status = node.create_publisher(String, "/swarm/status", 10)
        self.swarm_mission = node.create_publisher(String, "/swarm/mission", 10)
        self.swarm_map = node.create_publisher(OccupancyGrid, "/swarm/map", 1)
        self.environment = node.create_publisher(String, "/environment", 1)
        self.pointcloud = node.create_publisher(PointCloud2, "/sensors/pointcloud", 1)
        self.laserscan = node.create_publisher(LaserScan, "/sensors/scan", 1)

    def ensure_robot(self, robot_id: str) -> None:
        if robot_id in self.robot_publishers:
            return
        self.robot_publishers[robot_id] = {
            "pose": self.node.create_publisher(self.PoseStamped, f"/{robot_id}/pose", 10),
            "imu": self.node.create_publisher(self.Imu, f"/{robot_id}/imu", 10),
            "gps": self.node.create_publisher(self.NavSatFix, f"/{robot_id}/gps", 10),
            "battery": self.node.create_publisher(self.BatteryState, f"/{robot_id}/battery", 5),
            "status": self.node.create_publisher(self.String, f"/{robot_id}/status", 10),
            "path": self.node.create_publisher(self.Path, f"/{robot_id}/path", 5),
            "temperature": self.node.create_publisher(self.String, f"/{robot_id}/temperature", 2),
            "camera_status": self.node.create_publisher(self.String, f"/{robot_id}/camera_status", 2),
            "lidar_status": self.node.create_publisher(self.String, f"/{robot_id}/lidar_status", 2),
        }
        path = self.Path()
        path.header.frame_id = "map"
        self.path_cache[robot_id] = path

    def cache_telemetry(self, telemetry: dict[str, object]) -> None:
        robot_id = str(telemetry.get("robot_id", ""))
        if robot_id:
            self.robot_cache[robot_id] = telemetry

    def publish_cached_robot_topics(self) -> None:
        for robot_id, telemetry in list(self.robot_cache.items()):
            self.ensure_robot(robot_id)
            pubs = self.robot_publishers[robot_id]
            pose = self._pose(robot_id, telemetry)
            pubs["pose"].publish(pose)
            pubs["imu"].publish(self._imu(telemetry))
            pubs["gps"].publish(self._gps(telemetry))
            pubs["battery"].publish(self._battery(telemetry))
            status = self.String()
            status.data = json.dumps({"state": telemetry.get("state"), "mission": telemetry.get("mission"), "manual": telemetry.get("manual")})
            pubs["status"].publish(status)
            sensor_status = telemetry.get("sensor_status", {})
            if isinstance(sensor_status, dict):
                for key, topic in [("temperature_c", "temperature"), ("camera", "camera_status"), ("lidar", "lidar_status")]:
                    text = self.String()
                    text.data = str(sensor_status.get(key, ""))
                    pubs[topic].publish(text)
            path = self.path_cache[robot_id]
            path.header.stamp = self.node.get_clock().now().to_msg()
            path.poses.append(pose)
            if len(path.poses) > 300:
                path.poses = path.poses[-300:]
            pubs["path"].publish(path)

    def publish_swarm_status(self, status: dict[str, object]) -> None:
        msg = self.String()
        msg.data = json.dumps(status)
        self.swarm_status.publish(msg)

    def publish_mission(self, mission: dict[str, object]) -> None:
        msg = self.String()
        msg.data = json.dumps(mission)
        self.swarm_mission.publish(msg)

    def publish_environment(self, environment: dict[str, object]) -> None:
        msg = self.String()
        msg.data = json.dumps(environment)
        self.environment.publish(msg)
        grid = self.OccupancyGrid()
        grid.header.frame_id = "map"
        grid.info.width = int(environment.get("width", 0))
        grid.info.height = int(environment.get("height", 0))
        grid.info.resolution = 1.0
        size = grid.info.width * grid.info.height
        data = [0] * size
        for cell in environment.get("rough_cells", []):
            if isinstance(cell, dict):
                x = int(cell.get("x", 0))
                y = int(cell.get("y", 0))
                idx = y * grid.info.width + x
                if 0 <= idx < size:
                    data[idx] = 50
        grid.data = data
        self.swarm_map.publish(grid)
        cloud = self.PointCloud2()
        cloud.header.frame_id = "map"
        cloud.header.stamp = self.node.get_clock().now().to_msg()
        self.pointcloud.publish(cloud)
        scan = self.LaserScan()
        scan.header.frame_id = "map"
        scan.header.stamp = self.node.get_clock().now().to_msg()
        self.laserscan.publish(scan)

    def _pose(self, robot_id: str, telemetry: dict[str, object]) -> Any:
        pose = self.PoseStamped()
        pose.header.frame_id = "map"
        pose.header.stamp = self.node.get_clock().now().to_msg()
        pos = telemetry.get("position", [0.0, 0.0])
        if isinstance(pos, list) and len(pos) >= 2:
            pose.pose.position.x = float(pos[0])
            pose.pose.position.y = float(pos[1])
        heading = math.radians(float(telemetry.get("heading", 0.0)))
        pose.pose.orientation.z = math.sin(heading / 2.0)
        pose.pose.orientation.w = math.cos(heading / 2.0)
        return pose

    def _imu(self, telemetry: dict[str, object]) -> Any:
        msg = self.Imu()
        heading = math.radians(float(telemetry.get("heading", 0.0)))
        msg.orientation.z = math.sin(heading / 2.0)
        msg.orientation.w = math.cos(heading / 2.0)
        return msg

    def _gps(self, telemetry: dict[str, object]) -> Any:
        msg = self.NavSatFix()
        pos = telemetry.get("position", [0.0, 0.0])
        if isinstance(pos, list) and len(pos) >= 2:
            msg.latitude = float(pos[1])
            msg.longitude = float(pos[0])
        return msg

    def _battery(self, telemetry: dict[str, object]) -> Any:
        msg = self.BatteryState()
        msg.percentage = float(telemetry.get("battery", 0.0)) / 100.0
        return msg
