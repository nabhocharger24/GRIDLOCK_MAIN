from __future__ import annotations

from setuptools import find_packages, setup


setup(
    name="quadruped_sim_ros_bridge",
    version="0.1.0",
    packages=find_packages(exclude=["tests", "tests.*"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/quadruped_sim_ros_bridge"]),
        ("share/quadruped_sim_ros_bridge", ["package.xml"]),
        ("share/quadruped_sim_ros_bridge/launch", ["quadruped_sim/ros_bridge/launch/bridge.launch.py"]),
        ("share/quadruped_sim_ros_bridge/urdf", ["urdf/quadruped.urdf"]),
        ("share/quadruped_sim_ros_bridge/rviz", ["rviz/quadruped_sim.rviz"]),
        (
            "share/quadruped_sim_ros_bridge/action",
            [
                "quadruped_sim/ros_bridge/action/Patrol.action",
                "quadruped_sim/ros_bridge/action/Explore.action",
                "quadruped_sim/ros_bridge/action/GoTo.action",
                "quadruped_sim/ros_bridge/action/FollowLeader.action",
                "quadruped_sim/ros_bridge/action/ReturnHome.action",
            ],
        ),
    ],
    install_requires=["setuptools", "websockets"],
    zip_safe=True,
    maintainer="Quadruped Simulator Team",
    maintainer_email="developer@example.com",
    description="Optional ROS 2 bridge for the quadruped swarm simulator",
    license="MIT",
    entry_points={
        "console_scripts": [
            "quadruped_ros_bridge = quadruped_sim.ros_bridge.bridge:main",
            "quadruped_sim = quadruped_sim.main:main",
        ]
    },
)
