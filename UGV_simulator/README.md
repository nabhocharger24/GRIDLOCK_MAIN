# Quadruped Swarm Simulator

This project is a lightweight Python simulator for validating the architecture of an Arduino-compatible quadruped swarm before adding digital-twin realism. The simulator backend remains independent and can run without ROS 2. The graphical frontend is now native ROS 2 visualization through RViz2.

The simulator proves five things:

- Arduino motion command compatibility
- AI-agent communication through REST and WebSocket
- Multi-robot coordination
- Simple environment interaction
- Manual control through ROS topics/services or REST

## Features

- Fixed-timestep simulation loop at 30 Hz
- Robot manager for spawn, delete, reset, select, rename-ready IDs, and state inspection
- Arduino command parser for `w 0..6` commands from the firmware
- Simple 2D grid environment with terrain cost, rough terrain, hills, obstacles, and objects
- Swarm modes: patrol, follow leader, scatter, regroup, explore, return home
- Manual keyboard control using `W`, `A`, `S`, `D`, `Q`, `E`
- Simulated GPS, IMU, battery, camera, LiDAR, and temperature status
- REST API and one `/ws` telemetry stream
- ROS 2 bridge with topics, services, TF, URDF, MarkerArray, OccupancyGrid, Path, and RViz2 configuration
- CSV/JSON recording helper
- Standalone `test_api.py` regression tester

## Architecture

The Arduino firmware remains the reference for motion commands. The simulator parses the same command strings an AI agent can later send to the physical robot over Serial or Wi-Fi.

The simulator is the source of truth. ROS mirrors simulator state and forwards commands.

```text
RViz2 / ROS tools
      |
ROS bridge
      |
REST + WebSocket
      |
Simulator backend
```

Core modules:

- `simulation.py`: fixed timestep engine
- `robot.py`: robot state, command execution, sensors
- `robot_manager.py`: robot lifecycle and lookup
- `arduino_bridge.py`: firmware command parser and constant reader
- `environment.py` / `terrain.py`: grid, hills, rough terrain, objects
- `swarm.py`: swarm mode controller
- `mission.py`: mission lifecycle
- `manual_control.py`: manual input adapter
- `telemetry.py`: WebSocket telemetry hub
- `api/server.py`: FastAPI app
- `adapters/`: API client adapter used by ROS bridge tools
- `api_client/`: small stdlib REST client
- `network/`: WebSocket telemetry client
- `ros_bridge/`: ROS bridge, publishers, services, TF, markers, and launch files
- `test_api.py`: endpoint smoke/regression tests

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run The API Server

```powershell
python main.py --api
```

Open the generated FastAPI docs at:

```text
http://127.0.0.1:8000/docs
```

## Run ROS 2 Visualization

Start the API first:

```powershell
python main.py --api
```

Then in a ROS-sourced terminal:

```bash
ros2 launch quadruped_sim_ros_bridge bridge.launch.py api_url:=http://127.0.0.1:8000
```

RViz2 opens with TF, robot pose/path, terrain markers, rough terrain occupancy grid, text markers, and placeholder sensor displays.

## Manual Control

Use ROS topics/services or API calls:

```http
POST /manual/take_control
{"robot_id":"quad_01"}

POST /manual/keyboard
{"robot_id":"quad_01","key":"w"}
```

Keyboard mapping:

- `W`: forward
- `S`: backward
- `A`: turn left
- `D`: turn right
- `Q`: rotate left
- `E`: rotate right

## Arduino Commands

Send commands exactly like the firmware:

```http
POST /robot/quad_01/command
{"cmd":"w 1 20"}
```

Supported commands:

- `w 0 1`: stand
- `w 0 0`: sit
- `w 1 x`: walk forward
- `w 2 x`: walk backward
- `w 3 x`: turn right
- `w 4 x`: turn left
- `w 5 x`: handshake
- `w 6 x`: wave

## API Testing

Start the API server, then run:

```powershell
python test_api.py
```

The tester prints PASS/FAIL status, response times, WebSocket connectivity, and endpoint coverage.

## Troubleshooting

- If port `8000` is busy, run `python main.py --api --port 8001`.
- If WebSocket testing is skipped, install requirements again so `websockets` is available.
- If RViz2 is empty, confirm the API server and `quadruped_ros_bridge` are both running.

## Logs And Recordings

Runtime logs are written to separate files:

- `logs/program.log`: shared application log
- `logs/api.log`: REST and WebSocket server activity
- `logs/client.log`: REST client, ROS bridge, and WebSocket bridge activity

## Extension Guide

To add a new API feature:

1. Add or keep the REST endpoint in `api/server.py`.
2. Add the method to `adapters/base.py`.
3. Implement it in `adapters/local_adapter.py`.
4. Implement it in `adapters/api_adapter.py`.
5. Add a ROS topic, service, marker, or RViz display as needed.

This keeps ROS visualization separate from simulator logic.

## Future Improvements

- Better firmware motion replay from generated movement frames
- Save/load project files
- Richer terrain editor controls
- Replay viewer
- Optional plugin modules for MQTT, ROS2, gRPC, physics, or digital-twin rendering
