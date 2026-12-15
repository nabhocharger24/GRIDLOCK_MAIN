# RViz Guide

## Start The System

Terminal 1:

```bash
python main.py --api
```

Terminal 2:

```bash
python main.py --ros-bridge --api-url http://127.0.0.1:8000
```

Terminal 3:

```bash
rviz2 -d rviz/quadruped_sim.rviz
```

## Displays

Add these displays if they are not already visible:

- `TF`
- `MarkerArray` using `/environment/markers`
- `Map` using `/swarm/map`
- `Path` using `/quad_01/path`
- `Pose` using `/quad_01/pose`

## View Robot State

Robot pose comes from:

```text
/quad_01/pose
```

Robot path comes from:

```text
/quad_01/path
```

Battery:

```text
/quad_01/battery
```

Status:

```text
/quad_01/status
```

## View Environment

Environment objects appear as markers:

```text
/environment/markers
```

Rough terrain appears in the occupancy grid:

```text
/swarm/map
```

## Send A Command

```bash
ros2 topic pub --once /quad_01/command std_msgs/msg/String "{data: 'w 1 5'}"
```

Call stand service:

```bash
ros2 service call /quad_01/stand std_srvs/srv/Trigger {}
```

## Common Issues

If RViz shows no TF, check that the bridge is running and connected to the API.

If `/quad_01/path` is missing, wait for robot discovery or call `GET /robots` through the API to confirm the robot exists.

If the occupancy grid is empty, add rough terrain through the REST API or ROS command topic.
