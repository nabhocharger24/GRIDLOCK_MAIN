# ROS Architecture

## Goal

ROS 2 is a communication and visualization layer. The simulator remains the source of truth.

```text
ROS 2 tools / RViz / rosbag
          |
      ROS Bridge
          |
    REST + WebSocket
          |
 Existing Simulator
```

The simulator core does not import ROS packages.

## Bridge Modules

- `ros_bridge/bridge.py`: owns the ROS node lifecycle and synchronization timers
- `ros_bridge/publishers.py`: publishes robot, swarm, mission, and map topics
- `ros_bridge/subscribers.py`: receives `/robot_id/command` strings and forwards them to the simulator
- `ros_bridge/services.py`: exposes stand, sit, reset, calibrate, and emergency stop services
- `ros_bridge/tf_manager.py`: publishes the TF tree from simulator poses
- `ros_bridge/rviz_markers.py`: publishes environment markers
- `ros_bridge/rosbag_manager.py`: small helper around `ros2 bag`
- `ros_bridge/urdf_loader.py`: loads the quadruped URDF

## Topics

For every robot:

```text
/{robot_id}/pose
/{robot_id}/imu
/{robot_id}/gps
/{robot_id}/battery
/{robot_id}/status
/{robot_id}/path
/{robot_id}/command
```

Swarm and environment:

```text
/swarm/status
/swarm/mission
/swarm/map
/environment
/environment/markers
```

Robot IDs are discovered dynamically from `GET /robots`.

## Services

For every robot:

```text
/{robot_id}/stand
/{robot_id}/sit
/{robot_id}/reset
/{robot_id}/calibrate
/{robot_id}/emergency_stop
```

All services use `std_srvs/Trigger` and forward to existing simulator commands.

## Actions

Phase 1 includes action interface definitions under `ros_bridge/action/` and an isolated `actions.py` extension point. Generated Python action classes are created by a ROS workspace build, so runtime action servers should be enabled from this isolated module after colcon generation. This keeps action wiring separate from simulator logic.

Planned actions:

- Patrol
- Explore
- GoTo
- FollowLeader
- ReturnHome

## TF Tree

```text
map
├── quad_01
│   ├── quad_01/body
│   ├── quad_01/front_left_leg
│   ├── quad_01/front_right_leg
│   ├── quad_01/rear_left_leg
│   └── quad_01/rear_right_leg
├── quad_02
└── quad_03
```

Transforms mirror simulator state. No physics is computed in ROS.

## Synchronization

Fast updates:

- WebSocket telemetry fills the bridge robot cache.
- Timers publish pose, IMU, GPS, battery, status, paths, and TF.

Slow updates:

- REST snapshots publish mission, swarm status, environment, markers, and occupancy grid.

Commands:

- ROS command topic or service request
- Bridge forwards through REST
- Simulator executes
- Telemetry returns through WebSocket

ROS never owns state.
