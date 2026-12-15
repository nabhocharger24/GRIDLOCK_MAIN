from __future__ import annotations

from pathlib import Path


def quadruped_urdf_path() -> Path:
    try:
        from ament_index_python.packages import get_package_share_directory

        return Path(get_package_share_directory("quadruped_sim_ros_bridge")) / "urdf" / "quadruped.urdf"
    except Exception:
        return Path(__file__).resolve().parents[2] / "urdf" / "quadruped.urdf"


def load_quadruped_urdf() -> str:
    return quadruped_urdf_path().read_text(encoding="utf-8")
