from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError


class ApiTester:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.passed = 0
        self.failed = 0
        self.times: list[float] = []

    def run(self) -> None:
        tests = [
            ("GET", "/"),
            ("GET", "/robots"),
            ("POST", "/robots", {"robot_id": "quad_test", "x": 8, "y": 8}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 0 1"}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 0 0"}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 1 3"}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 2 2"}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 3 2"}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 4 2"}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 5 1"}),
            ("POST", "/robot/quad_test/command", {"cmd": "w 6 1"}),
            ("POST", "/robot/quad_test/queue", {"commands": ["w 0 1", "w 1 2", "w 0 0"]}),
            ("POST", "/robot/quad_test/manual"),
            ("POST", "/manual/take_control", {"robot_id": "quad_test"}),
            ("POST", "/manual/keyboard", {"robot_id": "quad_test", "key": "w"}),
            ("POST", "/manual/body_pose", {"robot_id": "quad_test", "z": 10}),
            ("POST", "/manual/joystick", {"robot_id": "quad_test", "x": 0.2}),
            ("POST", "/manual/release", {"robot_id": "quad_test"}),
            ("POST", "/robot/quad_test/autonomous"),
            ("POST", "/robot/quad_test/calibrate"),
            ("POST", "/robot/quad_test/emergency_stop"),
            ("POST", "/robot/quad_test/reset"),
            ("GET", "/robot/quad_test"),
            ("GET", "/robot/quad_test/telemetry"),
            ("GET", "/robot/quad_test/status"),
            ("GET", "/robot/quad_test/battery"),
            ("GET", "/robot/quad_test/sensors"),
            ("POST", "/swarm/start"),
            ("POST", "/swarm/patrol"),
            ("POST", "/swarm/follow_leader"),
            ("POST", "/swarm/scatter"),
            ("POST", "/swarm/regroup"),
            ("POST", "/swarm/explore"),
            ("POST", "/swarm/return_home"),
            ("POST", "/swarm/stop"),
            ("GET", "/swarm/status"),
            ("POST", "/mission/load", {"mission": {"name": "smoke"}}),
            ("POST", "/mission/start"),
            ("POST", "/mission/pause"),
            ("POST", "/mission/resume"),
            ("POST", "/mission/cancel"),
            ("GET", "/mission/status"),
            ("POST", "/environment/add_tree", {"x": 2, "y": 3}),
            ("POST", "/environment/add_rock", {"x": 4, "y": 3}),
            ("POST", "/environment/add_building", {"x": 6, "y": 3, "radius": 2}),
            ("POST", "/environment/add_hill", {"x": 10, "y": 10, "radius": 4, "height": 8}),
            ("POST", "/environment/add_rough_terrain", {"x": 12, "y": 12, "radius": 2}),
            ("GET", "/environment/state"),
            ("POST", "/simulation/start"),
            ("POST", "/simulation/pause"),
            ("POST", "/simulation/resume"),
            ("POST", "/simulation/speed", {"speed": 2}),
            ("POST", "/simulation/reset"),
            ("GET", "/simulation/state"),
        ]
        for method, path, *body in tests:
            self.call(method, path, body[0] if body else None)
        self.websocket_smoke()
        self.summary()

    def call(self, method: str, path: str, body: dict[str, object] | None = None) -> None:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urlrequest.Request(f"{self.base_url}{path}", data=data, method=method, headers={"Content-Type": "application/json"})
        start = time.perf_counter()
        try:
            with urlrequest.urlopen(req, timeout=5) as response:
                elapsed = (time.perf_counter() - start) * 1000
                payload = response.read()
                json.loads(payload or b"{}")
                self.times.append(elapsed)
                self.passed += 1
                print(f"PASS {method:4} {path:40} {elapsed:7.1f} ms")
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            self.failed += 1
            print(f"FAIL {method:4} {path:40} {exc}")

    def websocket_smoke(self) -> None:
        try:
            import websockets  # type: ignore
        except ImportError:
            print("SKIP WS   /ws                                      install 'websockets' for websocket validation")
            return

        async def _check() -> None:
            async with websockets.connect(self.base_url.replace("http", "ws") + "/ws", open_timeout=5) as ws:
                msg = await asyncio.wait_for(ws.recv(), timeout=5)
                json.loads(msg)

        start = time.perf_counter()
        try:
            asyncio.run(_check())
            elapsed = (time.perf_counter() - start) * 1000
            self.times.append(elapsed)
            self.passed += 1
            print(f"PASS WS   /ws                                      {elapsed:7.1f} ms")
        except Exception as exc:
            self.failed += 1
            print(f"FAIL WS   /ws                                      {exc}")

    def summary(self) -> None:
        print("\nSummary")
        print(f"Passed: {self.passed}")
        print(f"Failed: {self.failed}")
        if self.times:
            print(f"Response ms min/avg/max: {min(self.times):.1f}/{statistics.mean(self.times):.1f}/{max(self.times):.1f}")
        print("Coverage: robot, swarm, mission, environment, manual, simulation, telemetry, websocket")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    ApiTester(parser.parse_args().base_url).run()
