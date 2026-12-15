from __future__ import annotations

from typing import Any, Callable


class RosServiceServer:
    def __init__(self, node: Any, adapter: Any) -> None:
        from std_srvs.srv import Trigger

        self.node = node
        self.adapter = adapter
        self.Trigger = Trigger
        self.services: dict[str, Any] = {}
        self._create_global_services()

    def _create_global_services(self) -> None:
        global_handlers = {
            "/sim/list_robots": lambda: self.adapter.list_robots(),
            "/sim/spawn_robot": lambda: self.adapter.spawn_robot(),
            "/sim/start": lambda: self.adapter.start_simulation(),
            "/sim/pause": lambda: self.adapter.pause_simulation(),
            "/sim/resume": lambda: self.adapter.resume_simulation(),
            "/sim/reset": lambda: self.adapter.reset_simulation(),
            "/sim/reset_environment": lambda: self.adapter.reset_environment(),
            "/swarm/start_service": lambda: self.adapter.start_swarm(),
            "/swarm/stop_service": lambda: self.adapter.stop_swarm(),
            "/swarm/patrol_service": lambda: self.adapter.patrol(),
            "/swarm/explore_service": lambda: self.adapter.explore(),
            "/swarm/follow_leader_service": lambda: self.adapter.follow_leader(),
            "/swarm/scatter_service": lambda: self.adapter.scatter(),
            "/swarm/regroup_service": lambda: self.adapter.regroup(),
            "/swarm/return_home_service": lambda: self.adapter.return_home(),
            "/mission/start_service": lambda: self.adapter.start_mission(),
            "/mission/pause_service": lambda: self.adapter.pause_mission(),
            "/mission/resume_service": lambda: self.adapter.resume_mission(),
            "/mission/cancel_service": lambda: self.adapter.cancel_mission(),
        }
        for name, handler in global_handlers.items():
            self.services[name] = self.node.create_service(self.Trigger, name, self._trigger(handler))

    def ensure_robot(self, robot_id: str) -> None:
        for name, handler in {
            "stand": lambda rid=robot_id: self.adapter.send_command(rid, "w 0 1"),
            "sit": lambda rid=robot_id: self.adapter.send_command(rid, "w 0 0"),
            "reset": lambda rid=robot_id: self.adapter.reset(rid),
            "calibrate": lambda rid=robot_id: self.adapter.calibrate(rid),
            "emergency_stop": lambda rid=robot_id: self.adapter.emergency_stop(rid),
            "delete": lambda rid=robot_id: self.adapter.delete_robot(rid),
            "manual": lambda rid=robot_id: self.adapter.manual_mode(rid),
            "autonomous": lambda rid=robot_id: self.adapter.autonomous_mode(rid),
        }.items():
            service_name = f"/{robot_id}/{name}"
            if service_name not in self.services:
                self.services[service_name] = self.node.create_service(self.Trigger, service_name, self._trigger(handler))

    def _trigger(self, handler: Callable[[], object]) -> Callable[[Any, Any], Any]:
        def callback(request: Any, response: Any) -> Any:
            try:
                result = handler()
                response.success = True
                response.message = str(result)
            except Exception as exc:
                response.success = False
                response.message = str(exc)
            return response

        return callback
