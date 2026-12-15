from __future__ import annotations

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    api_url = LaunchConfiguration("api_url")
    package_share = FindPackageShare("quadruped_sim_ros_bridge")
    rviz_config = PathJoinSubstitution([package_share, "rviz", "quadruped_sim.rviz"])
    urdf_path = Path(get_package_share_directory("quadruped_sim_ros_bridge")) / "urdf" / "quadruped.urdf"
    robot_description = urdf_path.read_text(encoding="utf-8")
    return LaunchDescription(
        [
            DeclareLaunchArgument("api_url", default_value="http://127.0.0.1:8000"),
            Node(
                package="quadruped_sim_ros_bridge",
                executable="quadruped_ros_bridge",
                name="quadruped_sim_bridge",
                output="screen",
                arguments=["--api-url", api_url],
            ),
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                name="quadruped_robot_state_publisher",
                output="screen",
                parameters=[{"robot_description": robot_description}],
            ),
            ExecuteProcess(cmd=["rviz2", "-d", rviz_config], output="screen"),
        ]
    )
