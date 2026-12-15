from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect

from quadruped_sim.arduino_bridge import ArduinoBridge
from quadruped_sim.environment import Environment
from quadruped_sim.manual_control import ManualController
from quadruped_sim.mission import MissionController
from quadruped_sim.robot_manager import RobotManager
from quadruped_sim.simulation import SimulationEngine
from quadruped_sim.swarm import SwarmController
from quadruped_sim.telemetry import TelemetryHub
from quadruped_sim.logging_config import setup_logging

from .schemas import (
    CommandRequest,
    EnvironmentObjectRequest,
    ManualControlRequest,
    ManualKeyboardRequest,
    MissionLoadRequest,
    QueueRequest,
    RemoveObjectRequest,
    RoughTerrainRequest,
    SimulationSpeedRequest,
    SpawnRobotRequest,
)


setup_logging()

bridge = ArduinoBridge()
environment = Environment()
robots = RobotManager(bridge)
telemetry = TelemetryHub(robots)
simulation = SimulationEngine(robots, environment, telemetry)
swarm = SwarmController(robots)
mission = MissionController()
manual = ManualController(robots)

robots.spawn("quad_01", "quad_01", 5.0, 5.0)

app = FastAPI(title="Minimum Viable Quadruped Swarm Simulator", version="0.1.0")
logger = logging.getLogger("api")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    logger.info("%s %s status=%s %.1fms", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


@app.on_event("startup")
def _startup() -> None:
    simulation.start_background()


def _robot_or_404(robot_id: str):
    try:
        return robots.get(robot_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Robot not found: {robot_id}") from exc


@app.get("/")
def root() -> dict[str, object]:
    return {"name": app.title, "version": app.version, "docs": "/docs"}


@app.get("/robots")
def list_robots() -> list[dict[str, object]]:
    return [robot.telemetry() for robot in robots.all()]


@app.post("/robots")
def spawn_robot(request: SpawnRobotRequest) -> dict[str, object]:
    return robots.spawn(request.robot_id, request.name, request.x, request.y).telemetry()


@app.delete("/robot/{robot_id}")
def delete_robot(robot_id: str) -> dict[str, object]:
    return {"deleted": robots.delete(robot_id)}


@app.get("/robot/{robot_id}")
def get_robot(robot_id: str) -> dict[str, object]:
    return _robot_or_404(robot_id).telemetry()


@app.get("/robot/{robot_id}/telemetry")
def get_robot_telemetry(robot_id: str) -> dict[str, object]:
    return _robot_or_404(robot_id).telemetry()


@app.get("/robot/{robot_id}/status")
def get_robot_status(robot_id: str) -> dict[str, object]:
    robot = _robot_or_404(robot_id)
    return {"robot_id": robot_id, "status": robot.status, "mission": robot.mission, "health": robot.health}


@app.get("/robot/{robot_id}/battery")
def get_robot_battery(robot_id: str) -> dict[str, object]:
    robot = _robot_or_404(robot_id)
    return {"robot_id": robot_id, "battery": robot.battery}


@app.get("/robot/{robot_id}/sensors")
def get_robot_sensors(robot_id: str) -> dict[str, object]:
    return _robot_or_404(robot_id).sensors()


@app.post("/robot/{robot_id}/command")
def command_robot(robot_id: str, request: CommandRequest) -> dict[str, object]:
    try:
        robot = robots.queue_command(robot_id, request.as_raw())
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"queued": True, "robot": robot.telemetry()}


@app.post("/robot/{robot_id}/queue")
def queue_robot(robot_id: str, request: QueueRequest) -> dict[str, object]:
    try:
        for raw in request.commands:
            robots.queue_command(robot_id, raw)
        robot = robots.get(robot_id)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"queued": len(request.commands), "robot": robot.telemetry()}


@app.post("/robot/{robot_id}/manual")
def robot_manual(robot_id: str) -> dict[str, object]:
    robot = _robot_or_404(robot_id)
    robot.manual = True
    return robot.telemetry()


@app.post("/robot/{robot_id}/autonomous")
def robot_autonomous(robot_id: str) -> dict[str, object]:
    robot = _robot_or_404(robot_id)
    robot.manual = False
    return robot.telemetry()


@app.post("/robot/{robot_id}/calibrate")
def robot_calibrate(robot_id: str) -> dict[str, object]:
    robot = _robot_or_404(robot_id)
    robot.servo_values = [[90.0, 90.0, 90.0] for _ in range(4)]
    return {"calibrated": True, "robot": robot.telemetry()}


@app.post("/robot/{robot_id}/emergency_stop")
def robot_stop(robot_id: str) -> dict[str, object]:
    robot = _robot_or_404(robot_id)
    robot.emergency_stop()
    return robot.telemetry()


@app.post("/robot/{robot_id}/reset")
def robot_reset(robot_id: str) -> dict[str, object]:
    robot = _robot_or_404(robot_id)
    robot.reset()
    return robot.telemetry()


@app.post("/swarm/start")
def swarm_start() -> dict[str, object]:
    return swarm.set_mode("RUNNING")


@app.post("/swarm/stop")
def swarm_stop() -> dict[str, object]:
    return swarm.set_mode("STOPPED")


@app.post("/swarm/patrol")
def swarm_patrol() -> dict[str, object]:
    return swarm.set_mode("PATROL")


@app.post("/swarm/follow_leader")
def swarm_follow() -> dict[str, object]:
    return swarm.set_mode("FOLLOW_LEADER")


@app.post("/swarm/scatter")
def swarm_scatter() -> dict[str, object]:
    return swarm.set_mode("SCATTER")


@app.post("/swarm/regroup")
def swarm_regroup() -> dict[str, object]:
    return swarm.set_mode("REGROUP")


@app.post("/swarm/explore")
def swarm_explore() -> dict[str, object]:
    return swarm.set_mode("EXPLORE")


@app.post("/swarm/return_home")
def swarm_return() -> dict[str, object]:
    return swarm.set_mode("RETURN_HOME")


@app.get("/swarm/status")
def swarm_status() -> dict[str, object]:
    return swarm.status()


@app.post("/mission/load")
def mission_load(request: MissionLoadRequest) -> dict[str, object]:
    return mission.load(request.mission)


@app.post("/mission/start")
def mission_start() -> dict[str, object]:
    return mission.start()


@app.post("/mission/pause")
def mission_pause() -> dict[str, object]:
    return mission.pause()


@app.post("/mission/resume")
def mission_resume() -> dict[str, object]:
    return mission.resume()


@app.post("/mission/cancel")
def mission_cancel() -> dict[str, object]:
    return mission.cancel()


@app.get("/mission/status")
def mission_status() -> dict[str, object]:
    return mission.snapshot()


def _add_env(kind: str, request: EnvironmentObjectRequest) -> dict[str, object]:
    return environment.object_dict(environment.add_object(kind, request.x, request.y, request.radius, request.height, **request.data))


@app.post("/environment/add_tree")
def add_tree(request: EnvironmentObjectRequest) -> dict[str, object]:
    return _add_env("tree", request)


@app.post("/environment/add_rock")
def add_rock(request: EnvironmentObjectRequest) -> dict[str, object]:
    return _add_env("rock", request)


@app.post("/environment/add_building")
def add_building(request: EnvironmentObjectRequest) -> dict[str, object]:
    return _add_env("building", request)


@app.post("/environment/add_hill")
def add_hill(request: EnvironmentObjectRequest) -> dict[str, object]:
    return _add_env("hill", request)


@app.post("/environment/add_rough_terrain")
def add_rough(request: RoughTerrainRequest) -> dict[str, object]:
    environment.paint_rough(request.x, request.y, request.radius)
    return {"painted": True, "x": request.x, "y": request.y, "radius": request.radius}


@app.post("/environment/remove_object")
def remove_object(request: RemoveObjectRequest) -> dict[str, object]:
    return {"removed": environment.remove_object(request.object_id)}


@app.post("/environment/reset")
def reset_environment() -> dict[str, object]:
    environment.reset()
    return environment.snapshot()


@app.get("/environment/state")
def environment_state() -> dict[str, object]:
    return environment.snapshot()


@app.post("/manual/take_control")
def manual_take(request: ManualControlRequest) -> dict[str, object]:
    return manual.take_control(request.robot_id)


@app.post("/manual/release")
def manual_release(request: ManualControlRequest) -> dict[str, object]:
    return manual.release(request.robot_id)


@app.post("/manual/keyboard")
def manual_keyboard(request: ManualKeyboardRequest) -> dict[str, object]:
    return manual.keyboard(request.robot_id, request.key, request.dt, environment)


@app.post("/manual/joystick")
def manual_joystick(request: dict[str, object]) -> dict[str, object]:
    return {"accepted": True, "request": request}


@app.post("/manual/body_pose")
def manual_body_pose(request: dict[str, object]) -> dict[str, object]:
    return {"accepted": True, "request": request}


@app.post("/simulation/start")
def sim_start() -> dict[str, object]:
    simulation.start_background()
    return simulation.state()


@app.post("/simulation/pause")
def sim_pause() -> dict[str, object]:
    simulation.pause()
    return simulation.state()


@app.post("/simulation/resume")
def sim_resume() -> dict[str, object]:
    simulation.resume()
    return simulation.state()


@app.post("/simulation/reset")
def sim_reset() -> dict[str, object]:
    simulation.reset()
    return simulation.state()


@app.post("/simulation/speed")
def sim_speed(request: SimulationSpeedRequest) -> dict[str, object]:
    simulation.speed_multiplier = request.speed
    return simulation.state()


@app.get("/simulation/state")
def sim_state() -> dict[str, object]:
    return simulation.state()


@app.websocket("/ws")
async def ws(websocket: WebSocket) -> None:
    await websocket.accept()
    logger.info("websocket connected")
    try:
        async for payload in telemetry.subscribe():
            await websocket.send_json(payload)
    except WebSocketDisconnect:
        logger.info("websocket disconnected")
        return
