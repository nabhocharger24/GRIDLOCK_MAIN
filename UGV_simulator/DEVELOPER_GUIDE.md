# Developer Guide

## Architecture

The simulator backend is independent Python code. ROS 2 is the frontend and integration layer.

```text
RViz2 / ROS tools
      |
quadruped_sim.ros_bridge
      |
REST + WebSocket
      |
quadruped_sim backend
```

## Package Layout

```text
quadruped_sim/
  api/
  api_client/
  adapters/
  ros_bridge/
  arduino_bridge.py
  robot_manager.py
  simulation.py
  telemetry.py
```

## Adding A ROS Feature

1. Keep simulator logic in backend modules.
2. Add REST API if needed without breaking existing endpoints.
3. Add ROS publisher/subscriber/service in `quadruped_sim/ros_bridge/`.
4. Add RViz display config in `rviz/quadruped_sim.rviz`.
5. Add docs and tests.

Do not add custom desktop UI code. Use RViz, markers, TF, standard ROS topics, and services.

## Logging

- `logs/program.log`
- `logs/api.log`
- `logs/client.log`

## Tests

```bash
python test_api.py
python -m compileall quadruped_sim
```

After ROS build:

```bash
ros2 launch quadruped_sim_ros_bridge bridge.launch.py api_url:=http://127.0.0.1:8000
```
