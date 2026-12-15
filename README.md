# GRIDLOCK

GRIDLOCK is an open hardware and software hexapod robotics project. This repository contains the printable robot parts, an ESP32/PCA9685 servo controller, desktop control software, gait and inverse-kinematics tools, and **OVERLORD**, a companion UAV/UGV command dashboard and mission simulator.

> **Project status:** The repository combines robot control software with a separately runnable dashboard simulator and a LoRa ground-station integration client. The dashboard simulates fleet telemetry and dispatch unless connected to external hardware services. Review wiring, servo limits, radio configuration, and your operating environment before running a physical robot.

## Contents

| Directory | Purpose |
|---|---|
| [`3D_Design_Files/`](3D_Design_Files/) | STL meshes for the body, legs, feet, and joints. |
| [`Parts_Assembly_Images/`](Parts_Assembly_Images/) | Part references, component photos, calibration and animated assembly guides. |
| [`Circuit_Diagram.jpg`](Circuit_Diagram.jpg) | Electronics wiring reference. |
| [`software/hexapod_arduino/`](software/hexapod_arduino/) | ESP32 firmware, servo configuration, and precomputed gait lookup tables. |
| [`software/pc/`](software/pc/) | PySide6 desktop controller with TCP and Bluetooth client support. |
| [`software/path_tool/`](software/path_tool/) | NumPy path generation, inverse kinematics, configuration, generated lookup tables, and notebook. |
| [`overlords/`](overlords/) | FastAPI OVERLORD dashboard, fleet simulator, map/geofence planner, telemetry, detection and LoRa APIs. |
| [`Video_Elements/`](Video_Elements/) | Build and demonstration media. |

## System overview

### Hexapod controller

The ESP32 firmware drives two PCA9685 PWM boards (I²C addresses `0x40` and `0x41`) to control 18 servos. It uses precomputed motion tables for standby, directional walking, turning, climbing, body rotation/twist, and stand-up motions. The controller starts a Wi-Fi access point using values in `software/hexapod_arduino/config.h` and listens for colon-terminated commands on UDP port `1234`.

The desktop application in `software/pc/hexapod.py` sends commands over TCP or Bluetooth. It is a separate control interface; the OVERLORD dashboard does not automatically drive the ESP32 firmware. The controller's default access point credentials are placeholders and should be changed before use.

### Path generation

`software/path_tool/path_tool.py` builds six-leg motion paths from the robot geometry in `software/path_tool/config.json`; `path_lib.py` contains transforms and inverse kinematics. Generated integer servo tables are stored in `software/path_tool/motion.h` and mirrored in `software/hexapod_arduino/motion.h` for firmware use. The Jupyter notebook documents/generates lookup data.

### OVERLORD dashboard

OVERLORD is a local FastAPI web application under `overlords/`. It provides a browser dashboard, simulated UAV/UGV telemetry and video, polygon survey planning, scenario injection, detection/snapshot records, and LoRa packet ingestion. It can poll an optional external LoRa RX ground-station API and cache received mission imagery. By default, the fleet is simulated and the external service URL is configured in `overlords/app/config.py` (overridable with environment variables).

## Requirements

- Python 3.10 or newer for OVERLORD.
- Python with NumPy for path generation.
- PySide6 and psutil for the desktop controller.
- Arduino IDE or Arduino CLI with an ESP32 board package and the libraries used by the sketch: Adafruit PWM Servo Driver, ESPAsyncUDP, and ArduinoOTA.
- Robot hardware: ESP32, two PCA9685 boards, compatible servos, a suitable power supply, wiring, and a mechanically assembled frame.

The repository does not currently provide unified Python dependency manifests for the path tool and desktop controller. Install their dependencies in an isolated environment as needed (`numpy`; and `PySide6`, `psutil` respectively). OVERLORD has a pinned dependency list in `overlords/requirements.txt`.

## Run OVERLORD locally

From the repository root:

```bash
cd overlords
./run.sh
```

On Windows, run `run.bat` from the `overlords` directory. The launch scripts create a local `.venv`, install `requirements.txt`, and start the application on port `8000`.

Open:

- Dashboard: <http://localhost:8000>
- OpenAPI / Swagger UI: <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>
- Health: <http://localhost:8000/health>

To start manually instead:

```bash
cd overlords
python -m venv .venv
. .venv/bin/activate             # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

The default database is SQLite in `overlords/storage/`. `DATABASE_URL` can select a SQLAlchemy async database URL. `LORA_API_BASE_URL` points to an optional external LoRa RX API; `LORA_API_SYNC_INTERVAL` controls polling. See `overlords/app/config.py` for supported settings. The UI uses third-party map tile sources, so map imagery requires network access.

## Desktop controller

Install `PySide6` and `psutil`, then run from its directory so the UI and resources resolve correctly:

```bash
cd software/pc
python hexapod.py
```

The controller exposes TCP and Bluetooth client modes. Configure the robot endpoint/interface in the application. Bluetooth support depends on the host OS and its Bluetooth stack.

## Generate motion tables

Install NumPy, then run the generator from its directory:

```bash
python -m pip install numpy
cd software/path_tool
python path_tool.py
```

The generator reads `config.json` and writes `motion.h`. Review the resulting paths and servo limits before copying generated motion data into firmware or operating the robot. The notebook `lut_generator.ipynb` can also be opened with Jupyter.

## Firmware setup

1. Assemble the frame using the STL files and assembly references.
2. Wire the ESP32, both PCA9685 boards, and servo power according to `Circuit_Diagram.jpg` and the board/component requirements.
3. Install the ESP32 Arduino core and required libraries in the Arduino environment.
4. Review and adjust `config.h`: servo channel assignments, per-joint offsets, access point credentials, and UDP port.
5. Open `hexapod_arduino.ino` from `software/hexapod_arduino/`, select the correct ESP32 board and port, and upload.
6. Verify servo neutral positions and calibrate with the robot safely supported before walking.

The firmware expects commands such as `standby:`, `walk0:`, `walk180:`, `walkr90:`, `walkl90:`, `fastforward:`, `turnleft:`, `climbforward:`, `rotatez:`, and `twist:`. Commands are colon-terminated; see the command table in the sketch and the desktop client for the complete set.

## OVERLORD API overview

All HTTP routes are also described by the running OpenAPI document at `/docs`. Main endpoints include:

| Route | Description |
|---|---|
| `GET /health` | Application and simulator status. |
| `WS /api/telemetry/ws` | Live simulated fleet telemetry and alerts. |
| `GET /api/stream/uav`, `GET /api/stream/ugv` | MJPEG simulator video feeds. |
| `POST /api/geofence/generate-path` | Compute UAV survey and UGV perimeter routes. |
| `POST /api/geofence/upload` | Save and dispatch a planned route to the simulator. |
| `GET /api/detections` | List detection and mission records. |
| `POST /api/simulation/trigger` | Inject a simulator training scenario. |
| `POST /api/lora/rx` | Ingest LoRa packets. |
| `/api/lora-link/*` | Status, mission listing, imagery, tracks, and manual sync with an external RX API. |

The running dashboard's interactive API page provides request schemas and the complete route set.

## Data and configuration

- Dashboard data is stored under `overlords/storage/`; generated databases and snapshots are ignored by Git.
- Local `.env` files are ignored. Set environment variables before launching to override settings such as `DATABASE_URL`, `LORA_API_BASE_URL`, and `LORA_SERIAL_PORT`.
- `software/pc/config.json` is local controller configuration and is ignored.
- Do not commit access credentials, operational data, or private mission imagery.

## Repository maintenance

The two `motion.h` files are firmware lookup-table copies. If regenerating gait data, confirm that the generated tables in `software/path_tool/motion.h` and `software/hexapod_arduino/motion.h` stay in sync before flashing the controller.
