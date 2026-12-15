# API Reference

Base URL:

```text
http://127.0.0.1:8000
```

## Robot APIs

### List Robots

`GET /robots`

Response:

```json
[{"robot_id":"quad_01","position":[5,5],"battery":100}]
```

### Spawn Robot

`POST /robots`

Request:

```json
{"robot_id":"quad_02","name":"quad_02","x":8,"y":8}
```

### Delete Robot

`DELETE /robot/{id}`

Response:

```json
{"deleted":true}
```

### Get Robot

`GET /robot/{id}`

Returns the full telemetry snapshot.

### Execute Arduino Command

`POST /robot/{id}/command`

Request:

```json
{"cmd":"w 1 20"}
```

Alternative request:

```json
{"command":"w","mode":1,"value":20}
```

Response:

```json
{"queued":true,"robot":{"robot_id":"quad_01","current_command":null}}
```

Supported command strings:

- `w 0 1`: stand
- `w 0 0`: sit
- `w 1 x`: walk forward
- `w 2 x`: walk backward
- `w 3 x`: turn right
- `w 4 x`: turn left
- `w 5 x`: handshake
- `w 6 x`: wave

### Queue Commands

`POST /robot/{id}/queue`

Request:

```json
{"commands":["w 0 1","w 1 15","w 3 2","w 1 10","w 5 1","w 0 0"]}
```

### Manual Mode

`POST /robot/{id}/manual`

### Autonomous Mode

`POST /robot/{id}/autonomous`

### Calibrate Servos

`POST /robot/{id}/calibrate`

### Emergency Stop

`POST /robot/{id}/emergency_stop`

### Reset Robot

`POST /robot/{id}/reset`

### Telemetry, Status, Battery, Sensors

```http
GET /robot/{id}/telemetry
GET /robot/{id}/status
GET /robot/{id}/battery
GET /robot/{id}/sensors
```

## Swarm APIs

```http
POST /swarm/start
POST /swarm/stop
POST /swarm/patrol
POST /swarm/follow_leader
POST /swarm/scatter
POST /swarm/regroup
POST /swarm/explore
POST /swarm/return_home
GET /swarm/status
```

Each POST returns:

```json
{"running":true,"mode":"PATROL","robots":[]}
```

## Mission APIs

```http
POST /mission/load
POST /mission/start
POST /mission/pause
POST /mission/resume
POST /mission/cancel
GET /mission/status
```

Load request:

```json
{"mission":{"name":"patrol","targets":[[1,1],[10,10]]}}
```

## Environment APIs

```http
POST /environment/add_tree
POST /environment/add_rock
POST /environment/add_building
POST /environment/add_hill
POST /environment/add_rough_terrain
POST /environment/remove_object
POST /environment/reset
GET /environment/state
```

Object request:

```json
{"x":10,"y":12,"radius":2,"height":4,"data":{"label":"north hill"}}
```

Rough terrain request:

```json
{"x":10,"y":10,"radius":3}
```

Remove object request:

```json
{"object_id":"abc12345"}
```

## Manual Control APIs

```http
POST /manual/take_control
POST /manual/release
POST /manual/keyboard
POST /manual/joystick
POST /manual/body_pose
```

Keyboard request:

```json
{"robot_id":"quad_01","key":"w","dt":0.2}
```

## Simulation APIs

```http
POST /simulation/start
POST /simulation/pause
POST /simulation/resume
POST /simulation/reset
POST /simulation/speed
GET /simulation/state
```

Speed request:

```json
{"speed":2}
```

## WebSocket

Endpoint:

```text
ws://127.0.0.1:8000/ws
```

Message:

```json
{
  "timestamp": 172234.52,
  "robot_id": "quad_01",
  "current_command": "w 1 20",
  "step": 8,
  "remaining_steps": 12,
  "state": "MOVING",
  "battery": 94.6,
  "position": [12.5, 4.2],
  "heading": 90.0,
  "speed": 0.42,
  "mission": "PATROL",
  "manual": false
}
```

ROS bridge clients, RViz-backed tooling, and AI agents can subscribe to this same stream.
