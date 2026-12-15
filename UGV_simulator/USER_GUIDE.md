# User Guide

The graphical frontend is RViz2. The simulator backend, REST API, WebSocket telemetry, and Arduino command interpreter remain unchanged.

## Start

Terminal 1:

```bash
python main.py --api
```

Terminal 2:

```bash
ros2 launch quadruped_sim_ros_bridge bridge.launch.py api_url:=http://127.0.0.1:8000
```

## View Robots

RViz displays:

- TF frames
- URDF robot model
- `/quad_01/pose`
- `/quad_01/path`
- `/robots/text_markers`
- battery and mission text markers

## Send Robot Commands

Arduino-compatible command topic:

```bash
ros2 topic pub --once /quad_01/command std_msgs/msg/String "{data: 'w 1 5'}"
```

Services:

```bash
ros2 service call /quad_01/stand std_srvs/srv/Trigger {}
ros2 service call /quad_01/sit std_srvs/srv/Trigger {}
ros2 service call /quad_01/reset std_srvs/srv/Trigger {}
ros2 service call /quad_01/calibrate std_srvs/srv/Trigger {}
ros2 service call /quad_01/emergency_stop std_srvs/srv/Trigger {}
```

## Spawn And Manage Robots

```bash
ros2 service call /sim/spawn_robot std_srvs/srv/Trigger {}
ros2 service call /sim/list_robots std_srvs/srv/Trigger {}
ros2 service call /quad_01/delete std_srvs/srv/Trigger {}
```

## Manual Control

Publish simulator commands:

```bash
ros2 topic pub --once /sim/command std_msgs/msg/String "{data: '{\"action\":\"manual_keyboard\",\"robot_id\":\"quad_01\",\"key\":\"w\"}'}"
```

Keys supported by the backend: `W`, `A`, `S`, `D`, `Q`, `E`.

## Environment Editing

Use `/sim/command` JSON messages for backend edits and RViz markers for visualization. Interactive markers provide RViz handles for future drag/edit workflows.

Rough terrain appears in `/swarm/map`.

Environment markers appear in `/environment/markers`.

## Swarm And Mission

```bash
ros2 service call /swarm/start_service std_srvs/srv/Trigger {}
ros2 service call /swarm/patrol_service std_srvs/srv/Trigger {}
ros2 service call /swarm/explore_service std_srvs/srv/Trigger {}
ros2 service call /swarm/return_home_service std_srvs/srv/Trigger {}
ros2 service call /mission/start_service std_srvs/srv/Trigger {}
```

## API

The REST API remains fully compatible. Use `http://127.0.0.1:8000/docs` for direct testing.
