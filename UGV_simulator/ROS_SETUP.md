# ROS 2 Setup

This bridge is optional. The simulator backend, FastAPI server, and WebSocket API continue to work when ROS 2 is not installed.

## Install ROS 2

Use a normal ROS 2 desktop installation for your platform. On Ubuntu, Humble or newer is recommended.

Required ROS packages:

- `rclpy`
- `std_msgs`
- `std_srvs`
- `geometry_msgs`
- `sensor_msgs`
- `nav_msgs`
- `visualization_msgs`
- `tf2_ros`
- `rosbag2`
- `rviz2`

## Run The Simulator API

Start the simulator first:

```bash
python main.py --api
```

The simulator remains the master state.

## Run The Bridge

In a ROS-sourced terminal. If you are using a Python venv, create it with `--system-site-packages` or deactivate it for ROS commands so Python can see ROS packages such as `rclpy`.

```bash
source /opt/ros/jazzy/setup.bash
python -c "import rclpy; print('rclpy OK')"
```

Then run:

```bash
python main.py --ros-bridge --api-url http://127.0.0.1:8000
```

If ROS is missing, the command exits cleanly and the simulator keeps working.

## Colcon Workspace Option

Create a ROS workspace:

```bash
mkdir -p ~/quadruped_ws/src
```

Copy or symlink this repository into `~/quadruped_ws/src`, then build. Your earlier `0 packages finished` output means `src` was empty.

```bash
ln -s ~/FQAZKN1IEX51BNL_copy_20260629160126 ~/quadruped_ws/src/quadruped_sim_ros_bridge
cd ~/quadruped_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch quadruped_sim_ros_bridge bridge.launch.py api_url:=http://127.0.0.1:8000
```

If the symlink already exists, remove it first:

```bash
rm ~/quadruped_ws/src/quadruped_sim_ros_bridge
ln -s ~/FQAZKN1IEX51BNL_copy_20260629160126 ~/quadruped_ws/src/quadruped_sim_ros_bridge
```

## Launch RViz

```bash
rviz2 -d rviz/quadruped_sim.rviz
```

Add displays for:

- TF
- MarkerArray: `/environment/markers`
- OccupancyGrid: `/swarm/map`
- Path: `/quad_01/path`
- Pose: `/quad_01/pose`

## rosbag Recording

The bridge includes `RosbagManager` helper functions. You can also record directly:

```bash
ros2 bag record /swarm/status /swarm/mission /environment /quad_01/pose /quad_01/battery /quad_01/imu /quad_01/gps
```

Replay:

```bash
ros2 bag play <bag_folder>
```

## Troubleshooting

If `rclpy` cannot be imported, source your ROS environment:

```bash
source /opt/ros/jazzy/setup.bash
```

If `rclpy` works outside the venv but not inside the venv, recreate the venv:

```bash
deactivate
python3 -m venv --system-site-packages venv
source venv/bin/activate
pip install -r requirements.txt
source /opt/ros/jazzy/setup.bash
```

If topics are empty, confirm the simulator API is running and reachable at the bridge `--api-url`.

If robot topics do not appear, spawn at least one robot in the simulator. The bridge discovers robot IDs dynamically.
