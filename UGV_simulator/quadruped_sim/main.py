from __future__ import annotations

import argparse

import uvicorn

from quadruped_sim.config import API_HOST, API_PORT
from quadruped_sim.logging_config import setup_logging


def main() -> None:
    setup_logging()
    parser = argparse.ArgumentParser(description="Minimum Viable Quadruped Swarm Simulator")
    parser.add_argument("--api", action="store_true", help="Run FastAPI server")
    parser.add_argument("--ros-bridge", action="store_true", help="Run optional ROS 2 bridge")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000", help="Simulator API URL for ROS bridge")
    parser.add_argument("--host", default=API_HOST)
    parser.add_argument("--port", type=int, default=API_PORT)
    args, _ros_args = parser.parse_known_args()
    if args.ros_bridge:
        from quadruped_sim.ros_bridge.bridge import RosBridge

        raise SystemExit(RosBridge(args.api_url).start())
    uvicorn.run("quadruped_sim.api.server:app", host=args.host, port=args.port, reload=False, log_config=None)


if __name__ == "__main__":
    main()
