from __future__ import annotations

import subprocess
from pathlib import Path


class RosbagManager:
    def __init__(self) -> None:
        self.process: subprocess.Popen[str] | None = None

    def start_recording(self, output_dir: str = "rosbags") -> str:
        Path(output_dir).mkdir(exist_ok=True)
        if self.process:
            return "rosbag recording already running"
        self.process = subprocess.Popen(
            [
                "ros2",
                "bag",
                "record",
                "-o",
                output_dir,
                "/swarm/status",
                "/swarm/mission",
                "/environment",
            ],
            text=True,
        )
        return f"rosbag recording started: {output_dir}"

    def stop_recording(self) -> str:
        if not self.process:
            return "rosbag recording is not running"
        self.process.terminate()
        self.process = None
        return "rosbag recording stopped"

    def replay(self, bag_path: str) -> subprocess.Popen[str]:
        return subprocess.Popen(["ros2", "bag", "play", bag_path], text=True)
