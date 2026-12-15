from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from quadruped_sim.config import ARDUINO_FIRMWARE_FILE, COMMAND_STEP_SECONDS, FORWARD_STEP_M, TURN_STEP_DEG


COMMAND_NAMES = {
    0: "stand_sit",
    1: "forward",
    2: "backward",
    3: "turn_right",
    4: "turn_left",
    5: "handshake",
    6: "wave",
}


@dataclass(slots=True)
class ArduinoCommand:
    raw: str
    mode: int
    value: int
    name: str
    duration: float


class ArduinoBridge:
    """Small emulator for the Arduino SerialCommand interface used by the firmware."""

    def __init__(self, firmware_path: str | Path = ARDUINO_FIRMWARE_FILE) -> None:
        self.firmware_path = Path(firmware_path)
        self.constants = self._read_constants()

    def parse(self, raw: str) -> ArduinoCommand:
        parts = raw.strip().split()
        if len(parts) != 3 or parts[0] != "w":
            raise ValueError("Arduino command must look like: w <mode> <value>")
        mode = int(parts[1])
        value = int(parts[2])
        if mode not in COMMAND_NAMES:
            raise ValueError(f"Unsupported Arduino command mode: {mode}")
        steps = max(1, abs(value))
        if mode == 0:
            steps = 1
        return ArduinoCommand(raw=f"w {mode} {value}", mode=mode, value=value, name=COMMAND_NAMES[mode], duration=steps * COMMAND_STEP_SECONDS)

    def _read_constants(self) -> dict[str, float]:
        if not self.firmware_path.exists():
            return {}
        text = self.firmware_path.read_text(encoding="utf-8", errors="ignore")
        constants: dict[str, float] = {}
        for name, value in re.findall(r"const\s+float\s+(\w+)\s*=\s*(-?\d+(?:\.\d+)?)", text):
            constants[name] = float(value)
        constants.setdefault("forward_step_m", FORWARD_STEP_M)
        constants.setdefault("turn_step_deg", TURN_STEP_DEG)
        return constants
