# Installation

## Prerequisites

- Python 3.10+
- ROS 2 Jazzy for ROS visualization
- `colcon`
- RViz2

Python packages:

```bash
pip install -r requirements.txt
```

ROS packages:

```bash
sudo apt install ros-jazzy-rviz2 ros-jazzy-robot-state-publisher ros-jazzy-interactive-markers ros-jazzy-tf2-ros
```

## Run Backend Only

```bash
python main.py --api
```

The REST API remains available at:

```text
http://127.0.0.1:8000/docs
```

## Build ROS Package

```bash
mkdir -p ~/quadruped_ws/src
ln -s ~/FQAZKN1IEX51BNL_copy_20260629160126 ~/quadruped_ws/src/quadruped_sim_ros_bridge
cd ~/quadruped_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Launch ROS Frontend

Start the simulator API in one terminal:

```bash
python main.py --api
```

Start ROS/RViz in another terminal:

```bash
cd ~/quadruped_ws
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch quadruped_sim_ros_bridge bridge.launch.py api_url:=http://127.0.0.1:8000
```

## Troubleshooting

If the package is not found, rebuild after linking the repo into `~/quadruped_ws/src`.

If `rclpy` is missing inside a virtual environment, recreate the venv with:

```bash
python3 -m venv --system-site-packages venv
```

If RViz opens but no robot appears, confirm the API server is running and `GET /robots` returns `quad_01`.
