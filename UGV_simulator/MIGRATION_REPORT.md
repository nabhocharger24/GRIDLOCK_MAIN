# Migration Report

## Summary

The project has been migrated from the former desktop frontend to a ROS 2/RViz2 frontend. The simulator backend, Arduino command layer, REST API, WebSocket API, and public backend class names remain unchanged.

## Deleted Files

- `quadruped_sim/gui_app.py`
- `quadruped_sim/video_recorder.py`
- `quadruped_sim/widgets/*`
- `quadruped_sim/controllers/*`
- `quadruped_sim/models/*`
- `quadruped_sim/adapters/local_adapter.py`

## Preserved Backend Classes

- `ArduinoBridge`
- `RobotManager`
- `SimulationEngine`
- `TelemetryHub`
- `MissionController`
- `ManualController`
- `SwarmController`

## Current Package Tree

```text
quadruped_sim/
  api/
  api_client/
  adapters/
  network/
  ros_bridge/
  arduino_bridge.py
  config.py
  environment.py
  manual_control.py
  mission.py
  recorder.py
  robot.py
  robot_manager.py
  sensors.py
  simulation.py
  swarm.py
  telemetry.py
  terrain.py
```

## ROS Frontend

RViz2 now provides visualization using:

- TF
- URDF RobotModel
- MarkerArray
- Interactive markers
- Path
- OccupancyGrid
- LaserScan placeholder
- PointCloud2 placeholder
- text markers for robot status, battery, mission, and names

## setup.py

Uses `find_packages()` and installs:

- `quadruped_sim`
- ROS launch files
- URDF
- RViz configuration
- action definitions

## Verification

- No desktop UI dependency remains.
- `requirements.txt` contains only backend/API/WebSocket dependencies.
- REST/WebSocket API remains unchanged.
- `quadruped_ros_bridge` entry point remains.
- `python -m compileall quadruped_sim` passes.
- Existing `test_api.py` remains the API regression test.
