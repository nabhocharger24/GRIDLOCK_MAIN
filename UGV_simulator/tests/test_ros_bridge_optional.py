from __future__ import annotations

from pathlib import Path


def test_ros_bridge_imports_without_ros() -> None:
    from quadruped_sim.ros_bridge import ros_available

    assert isinstance(ros_available(), bool)


def test_urdf_exists_and_has_robot() -> None:
    from quadruped_sim.ros_bridge.urdf_loader import load_quadruped_urdf, quadruped_urdf_path

    assert quadruped_urdf_path().exists()
    assert "<robot" in load_quadruped_urdf()


def test_ros_bridge_files_present() -> None:
    required = [
        "ros_bridge/bridge.py",
        "ros_bridge/publishers.py",
        "ros_bridge/subscribers.py",
        "ros_bridge/services.py",
        "ros_bridge/tf_manager.py",
        "ros_bridge/rviz_markers.py",
        "ros_bridge/rosbag_manager.py",
        "ros_bridge/launch/bridge.launch.py",
        "urdf/quadruped.urdf",
    ]
    for path in required:
        assert Path(path).exists(), path
