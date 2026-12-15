"""
QuadPod BLE Control Station
---------------------------
Windows Tkinter GUI for a BLE UART-style robot controller.

Dependencies:
    pip install bleak

Default protocol:
    w 0 1  -> stand
    w 0 0  -> sit
    w 1 x  -> forward x steps
    w 2 x  -> backward x steps
    w 3 x  -> right turn x steps
    w 4 x  -> left turn x steps
    w 5 x  -> hand shake x times
    w 6 x  -> hand wave x times

Default BLE characteristics discovered from the user's module:
    FFE1 = write + notify
    FFE2 = write

IMPORTANT:
    No emergency-stop command is assumed because the supplied robot protocol
    does not define one. Configure Stop command in Settings only if your
    Arduino firmware supports a real stop command.
"""

import asyncio
import json
import queue
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox


try:
    from bleak import BleakClient, BleakScanner
except ImportError:
    BleakClient = None
    BleakScanner = None


APP_TITLE = "QuadPod Control Station"
CONFIG_FILE = Path(__file__).with_name("quadpod_config.json")

DEFAULT_CONFIG = {
    "device_name": "HC-05",
    "address": "",
    "write_uuid": "0000ffe1-0000-1000-8000-00805f9b34fb",
    "notify_uuid": "0000ffe1-0000-1000-8000-00805f9b34fb",
    "alternate_write_uuid": "0000ffe2-0000-1000-8000-00805f9b34fb",
    "line_ending": "\\n",
    "step_count": 1,
    "gesture_count": 1,
    "auto_reconnect": True,
    "reconnect_delay": 3,
    "keyboard_enabled": True,
    "key_repeat_guard_ms": 180,
    "stop_command": "",
    "stand_command": "w 0 1",
    "sit_command": "w 0 0",
    "forward_command": "w 1 {steps}",
    "backward_command": "w 2 {steps}",
    "right_command": "w 3 {steps}",
    "left_command": "w 4 {steps}",
    "shake_command": "w 5 {count}",
    "wave_command": "w 6 {count}",
}


def load_config():
    cfg = DEFAULT_CONFIG.copy()
    try:
        if CONFIG_FILE.exists():
            with CONFIG_FILE.open("r", encoding="utf-8") as f:
                user_cfg = json.load(f)
            if isinstance(user_cfg, dict):
                cfg.update(user_cfg)
    except Exception:
        pass
    return cfg


def save_config_file(cfg):
    with CONFIG_FILE.open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4)


class BLEWorker:
    """Owns the asyncio loop and all Bleak operations in a background thread."""

    UART_CHARACTERISTIC = "0000ffe1-0000-1000-8000-00805f9b34fb"
    ALT_CHARACTERISTIC = "0000ffe2-0000-1000-8000-00805f9b34fb"

    def __init__(self, event_queue):
        self.events = event_queue
        self.loop = None
        self.thread = None
        self.client = None
        self.device = None
        self.connected_address = None
        self.device_name = None
        self.write_uuid = self.UART_CHARACTERISTIC
        self.notify_uuid = self.UART_CHARACTERISTIC
        self.stop_event = threading.Event()
        self.reconnect_enabled = True
        self.reconnect_delay = 3
        self._reconnect_scheduled = False
        self._manual_disconnect = False

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(
            target=self._thread_main,
            name="QuadPod-BLE",
            daemon=True,
        )
        self.thread.start()

    def _thread_main(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._idle())
        finally:
            pending = asyncio.all_tasks(self.loop)
            for task in pending:
                task.cancel()
            if pending:
                try:
                    self.loop.run_until_complete(
                        asyncio.gather(*pending, return_exceptions=True)
                    )
                except Exception:
                    pass
            self.loop.close()

    async def _idle(self):
        while not self.stop_event.is_set():
            await asyncio.sleep(0.2)

        await self._safe_disconnect()

    def run(self, coro):
        """Submit a coroutine to the BLE event loop."""
        if self.loop and self.loop.is_running():
            return asyncio.run_coroutine_threadsafe(coro, self.loop)
        try:
            coro.close()
        except Exception:
            pass
        return None

    async def scan(self):
        if BleakScanner is None:
            self.events.put(
                ("error", "Bleak is not installed. Run: python -m pip install bleak")
            )
            return

        self.events.put(("scan_started", None))
        try:
            # Use discover() for the GUI list. Connection itself deliberately
            # uses find_device_by_name(), matching the known-good terminal code.
            devices = await BleakScanner.discover(timeout=6.0)

            result = []
            seen = set()
            for d in devices:
                address = getattr(d, "address", "") or ""
                name = getattr(d, "name", None) or "Unknown"
                key = (name.lower(), address.lower())
                if key in seen:
                    continue
                seen.add(key)
                result.append({"name": name, "address": address})

            result.sort(key=lambda x: (x["name"] or "").lower())
            self.events.put(("scan_result", result))
        except Exception as e:
            self.events.put(
                ("error", f"BLE scan failed: {type(e).__name__}: {e}")
            )
        finally:
            self.events.put(("scan_finished", None))

    async def _find_device(self, name=None, address=None, timeout=10.0):
        """
        Find the robot exactly like the known-good terminal program:
        NAME FIRST, ADDRESS ONLY AS A FALLBACK.

        This is intentional on Windows. A cached/stale BLE address can cause
        Bleak to connect to a different Windows Bluetooth device.
        """
        device = None

        if name:
            self.events.put(("info", f"Searching specifically for '{name}'..."))
            device = await BleakScanner.find_device_by_name(
                name,
                timeout=timeout,
            )

        if device is None and address:
            self.events.put(
                ("info", f"Name search failed; trying address {address}...")
            )
            device = await BleakScanner.find_device_by_address(
                address,
                timeout=timeout,
            )

        return device

    async def _inspect_and_configure_gatt(self):
        """Verify the actual connected device exposes the expected HC-05 UART."""
        if not self.client or not self.client.is_connected:
            raise RuntimeError("BLE client is not connected.")

        available = []
        for service in self.client.services:
            for char in service.characteristics:
                available.append(
                    (
                        char.uuid.lower(),
                        {str(p).lower() for p in char.properties},
                    )
                )

        ffe1 = self.UART_CHARACTERISTIC.lower()
        ffe2 = self.ALT_CHARACTERISTIC.lower()

        ffe1_entry = next(
            ((uuid, props) for uuid, props in available if uuid == ffe1),
            None,
        )

        if ffe1_entry is None:
            pretty = ", ".join(
                f"{uuid} ({', '.join(sorted(props))})"
                for uuid, props in available
            )
            raise RuntimeError(
                "Connected device does not expose HC-05 FFE1. "
                "The wrong BLE device may have been connected. "
                f"Available characteristics: {pretty or 'none'}"
            )

        ffe1_props = ffe1_entry[1]
        if "write" not in ffe1_props:
            raise RuntimeError(
                "HC-05 FFE1 was found, but it does not advertise normal "
                f"'write' support. Properties: {sorted(ffe1_props)}"
            )

        # FFE1 is the confirmed command characteristic.
        self.write_uuid = self.UART_CHARACTERISTIC
        self.notify_uuid = (
            self.UART_CHARACTERISTIC
            if "notify" in ffe1_props
            else None
        )

        # FFE2 is intentionally NOT used automatically. The robot's known-good
        # program writes commands to FFE1 with response=True.
        _ = ffe2

        if self.notify_uuid:
            try:
                await self.client.start_notify(
                    self.notify_uuid,
                    self._notification_handler,
                )
            except Exception as e:
                self.notify_uuid = None
                self.events.put(
                    ("info", f"FFE1 notification setup unavailable: {e}")
                )

        return available

    async def connect(
        self,
        address=None,
        name=None,
        write_uuid=None,
        notify_uuid=None,
        alternate_write_uuid=None,
        auto_reconnect=True,
        reconnect_delay=3,
    ):
        if BleakClient is None:
            self.events.put(
                ("error", "Bleak is not installed. Run: python -m pip install bleak")
            )
            return

        self.reconnect_enabled = bool(auto_reconnect)
        self.reconnect_delay = max(1, int(reconnect_delay))
        self._manual_disconnect = False
        self._reconnect_scheduled = False

        if self.client and self.client.is_connected:
            self.events.put(("info", "Already connected."))
            return

        self.events.put(("connecting", None))

        try:
            # Ignore user-configured UUIDs for command transport on this
            # particular robot. FFE1 is established by the known-good program.
            self.write_uuid = self.UART_CHARACTERISTIC
            self.notify_uuid = self.UART_CHARACTERISTIC

            device = await self._find_device(
                name=name,
                address=address,
                timeout=10.0,
            )

            if device is None:
                raise RuntimeError(
                    f"Device '{name or address or 'HC-05'}' was not found."
                )

            self.device = device
            self.device_name = getattr(device, "name", None) or name or "Unknown"
            self.connected_address = getattr(device, "address", None)

            self.client = BleakClient(
                device,
                disconnected_callback=self._disconnected_callback,
            )

            await self.client.connect()

            await self._inspect_and_configure_gatt()

            self.events.put(
                (
                    "connected",
                    {
                        "name": self.device_name,
                        "address": self.connected_address or "",
                        "write_uuid": self.write_uuid,
                        "notify_uuid": self.notify_uuid or "",
                    },
                )
            )

        except Exception as e:
            self.events.put(
                ("error", f"Connection failed: {type(e).__name__}: {e}")
            )
            await self._safe_disconnect()
            self.client = None

    def _notification_handler(self, sender, data):
        try:
            text = bytes(data).decode("utf-8", errors="replace").rstrip("\r\n")
        except Exception:
            text = repr(bytes(data))
        self.events.put(("rx", text))

    def _disconnected_callback(self, client):
        self.events.put(("disconnected", None))

        if (
            self.reconnect_enabled
            and not self.stop_event.is_set()
            and not self._manual_disconnect
            and not self._reconnect_scheduled
        ):
            self._reconnect_scheduled = True
            future = self.run(self._reconnect())
            if future is None:
                self._reconnect_scheduled = False

    async def _reconnect(self):
        try:
            await asyncio.sleep(max(1, self.reconnect_delay))

            if (
                self.stop_event.is_set()
                or self._manual_disconnect
                or not self.reconnect_enabled
            ):
                return

            name = self.device_name or (
                self.device.name if self.device else None
            )
            address = self.connected_address

            self.events.put(
                ("info", "Attempting automatic reconnect (name-first)...")
            )

            # Same rule as initial connection: NAME FIRST.
            device = await self._find_device(
                name=name,
                address=address,
                timeout=10.0,
            )

            if device is None:
                self.events.put(("info", "Reconnect: device not found."))
                return

            await self._safe_disconnect()

            self.device = device
            self.device_name = getattr(device, "name", None) or name or "Unknown"
            self.connected_address = getattr(device, "address", None)

            self.client = BleakClient(
                device,
                disconnected_callback=self._disconnected_callback,
            )
            await self.client.connect()

            await self._inspect_and_configure_gatt()

            self.events.put(
                (
                    "connected",
                    {
                        "name": self.device_name,
                        "address": self.connected_address or "",
                        "write_uuid": self.write_uuid,
                        "notify_uuid": self.notify_uuid or "",
                    },
                )
            )
        except Exception as e:
            self.events.put(
                ("error", f"Reconnect failed: {type(e).__name__}: {e}")
            )
            await self._safe_disconnect()
            self.client = None
        finally:
            self._reconnect_scheduled = False

    async def send(self, command, line_ending="\n"):
        """
        Send exactly the payload used by the known-good terminal program:
            (command + "\\n").encode("utf-8")
        and response=True to FFE1.

        line_ending is accepted for API compatibility, but the robot protocol
        is deliberately fixed to '\\n' because that is what is confirmed to work.
        """
        if not self.client or not self.client.is_connected:
            self.events.put(("error", "Robot is not connected."))
            return

        command = str(command).strip()
        if not command:
            return

        data = (command + "\n").encode("utf-8")
        self.events.put(("tx_attempt", repr(data)))

        try:
            await self.client.write_gatt_char(
                self.UART_CHARACTERISTIC,
                data,
                response=True,
            )
            self.events.put(("tx_ok", command))
            self.events.put(("info", f"Sent successfully: {repr(data)}"))
        except Exception as e:
            self.events.put(
                (
                    "error",
                    f"BLE write failed: {type(e).__name__}: {e}",
                )
            )

    async def disconnect(self):
        self._manual_disconnect = True
        self.reconnect_enabled = False
        self._reconnect_scheduled = False
        await self._safe_disconnect()
        self.client = None
        self.events.put(("disconnected", None))

    async def _safe_disconnect(self):
        client = self.client
        if not client:
            return

        try:
            if client.is_connected:
                if self.notify_uuid:
                    try:
                        await client.stop_notify(self.notify_uuid)
                    except Exception:
                        pass
                await client.disconnect()
        except Exception:
            pass

    def shutdown(self):
        self._manual_disconnect = True
        self.reconnect_enabled = False
        self.stop_event.set()

        if self.loop and self.loop.is_running():
            try:
                future = asyncio.run_coroutine_threadsafe(
                    self._safe_disconnect(),
                    self.loop,
                )
                future.result(timeout=3)
            except Exception:
                pass


class QuadPodApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1180x780")
        self.root.minsize(1000, 680)

        self.cfg = load_config()
        self.events = queue.Queue()
        self.ble = BLEWorker(self.events)
        self.ble.start()

        self.connected = False
        self.devices = []
        self.pressed_keys = set()
        self.last_key_time = {}
        self.command_history = []
        self.history_index = -1

        self.status_var = tk.StringVar(value="Disconnected")
        self.device_var = tk.StringVar(value=self.cfg["device_name"])
        self.address_var = tk.StringVar(value=self.cfg["address"])
        self.step_var = tk.IntVar(value=int(self.cfg["step_count"]))
        self.gesture_var = tk.IntVar(value=int(self.cfg["gesture_count"]))
        self.keyboard_var = tk.BooleanVar(value=self.cfg["keyboard_enabled"])
        self.auto_reconnect_var = tk.BooleanVar(value=self.cfg["auto_reconnect"])
        self.line_ending_var = tk.StringVar(value=self.cfg["line_ending"])

        self._setup_style()
        self._build_ui()
        self._bind_keyboard()

        self.root.after(80, self.process_events)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.log("SYSTEM", "QuadPod Control Station started.")
        self.log("SYSTEM", "Scan for HC-05, then connect. Connection is name-first.")
        self.log("SYSTEM", "Commands use FFE1 + response=True + newline, matching the working terminal program.")
        self.log("SYSTEM", "Keyboard: W/A/S/D = movement, Space = stand, X = sit.")

    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10))
        style.configure("Status.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Big.TButton", font=("Segoe UI", 12, "bold"), padding=(18, 14))
        style.configure("Move.TButton", font=("Segoe UI", 11, "bold"), padding=(18, 12))
        style.configure("Danger.TButton", font=("Segoe UI", 12, "bold"), padding=(20, 14))
        style.configure("Card.TLabelframe", padding=10)

    def _build_ui(self):
        root = self.root

        header = ttk.Frame(root, padding=(18, 14))
        header.pack(fill="x")

        ttk.Label(header, text="QuadPod Control Station", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="BLE control • live robot telemetry • keyboard operation",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        status_frame = ttk.Frame(header)
        status_frame.pack(side="right", anchor="e")

        self.status_dot = tk.Label(
            status_frame, text="●", font=("Segoe UI", 20), fg="#c0392b"
        )
        self.status_dot.pack(side="left", padx=(0, 8))
        ttk.Label(status_frame, textvariable=self.status_var, style="Status.TLabel").pack(side="left")

        body = ttk.Frame(root, padding=(18, 0, 18, 18))
        body.pack(fill="both", expand=True)

        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))

        right = ttk.Frame(body, width=390)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        self._build_connection(left)
        self._build_controls(left)
        self._build_custom_command(left)

        self._build_monitor(right)
        self._build_settings(right)

    def _build_connection(self, parent):
        box = ttk.LabelFrame(parent, text="Bluetooth / BLE Connection", style="Card.TLabelframe")
        box.pack(fill="x", pady=(0, 10))

        row1 = ttk.Frame(box)
        row1.pack(fill="x", pady=4)

        ttk.Label(row1, text="Device:").pack(side="left")
        self.device_combo = ttk.Combobox(
            row1, textvariable=self.device_var, width=28, state="normal"
        )
        self.device_combo.pack(side="left", padx=6)

        ttk.Button(row1, text="SCAN", command=self.scan).pack(side="left", padx=4)
        self.connect_button = ttk.Button(row1, text="CONNECT", command=self.connect)
        self.connect_button.pack(side="left", padx=4)
        self.disconnect_button = ttk.Button(
            row1, text="DISCONNECT", command=self.disconnect, state="disabled"
        )
        self.disconnect_button.pack(side="left", padx=4)

        row2 = ttk.Frame(box)
        row2.pack(fill="x", pady=4)

        ttk.Label(row2, text="Address (fallback only):").pack(side="left")
        ttk.Entry(row2, textvariable=self.address_var, width=24).pack(side="left", padx=6)
        ttk.Button(
            row2, text="CLEAR", command=lambda: self.address_var.set("")
        ).pack(side="left", padx=(4, 0))

        ttk.Label(row2, text="Line ending:").pack(side="left", padx=(12, 4))
        ttk.Combobox(
            row2,
            textvariable=self.line_ending_var,
            values=["\\n", "\\r", "\\r\\n", "none"],
            width=8,
            state="readonly",
        ).pack(side="left")

        self.scan_status = ttk.Label(box, text="Ready.")
        self.scan_status.pack(anchor="w", pady=(5, 0))

    def _build_controls(self, parent):
        box = ttk.LabelFrame(parent, text="Robot Control", style="Card.TLabelframe")
        box.pack(fill="both", expand=True, pady=(0, 10))

        params = ttk.Frame(box)
        params.pack(fill="x", pady=(0, 10))

        ttk.Label(params, text="Movement steps:").pack(side="left")
        ttk.Spinbox(
            params, from_=1, to=999, textvariable=self.step_var, width=6
        ).pack(side="left", padx=5)

        ttk.Label(params, text="Gesture count:").pack(side="left", padx=(20, 0))
        ttk.Spinbox(
            params, from_=1, to=999, textvariable=self.gesture_var, width=6
        ).pack(side="left", padx=5)

        ttk.Checkbutton(
            params, text="Keyboard control", variable=self.keyboard_var
        ).pack(side="right")

        grid = ttk.Frame(box)
        grid.pack(expand=True)

        ttk.Button(
            grid, text="▲\nFORWARD", style="Move.TButton",
            command=lambda: self.move("forward")
        ).grid(row=0, column=1, padx=8, pady=8, sticky="nsew")

        ttk.Button(
            grid, text="↺\nLEFT", style="Move.TButton",
            command=lambda: self.move("left")
        ).grid(row=1, column=0, padx=8, pady=8, sticky="nsew")

        ttk.Button(
            grid, text="STAND", style="Big.TButton",
            command=self.stand
        ).grid(row=1, column=1, padx=8, pady=8, sticky="nsew")

        ttk.Button(
            grid, text="↻\nRIGHT", style="Move.TButton",
            command=lambda: self.move("right")
        ).grid(row=1, column=2, padx=8, pady=8, sticky="nsew")

        ttk.Button(
            grid, text="▼\nBACKWARD", style="Move.TButton",
            command=lambda: self.move("backward")
        ).grid(row=2, column=1, padx=8, pady=8, sticky="nsew")

        ttk.Button(
            grid, text="SIT", style="Big.TButton",
            command=self.sit
        ).grid(row=3, column=0, padx=8, pady=(14, 8), sticky="nsew")

        ttk.Button(
            grid, text="SHAKE", style="Big.TButton",
            command=self.shake
        ).grid(row=3, column=1, padx=8, pady=(14, 8), sticky="nsew")

        ttk.Button(
            grid, text="WAVE", style="Big.TButton",
            command=self.wave
        ).grid(row=3, column=2, padx=8, pady=(14, 8), sticky="nsew")

        # The command is configurable in Settings.
        ttk.Button(
            grid, text="EMERGENCY STOP", style="Danger.TButton",
            command=self.emergency_stop
        ).grid(row=4, column=0, columnspan=3, padx=8, pady=(14, 4), sticky="ew")

        ttk.Label(
            box,
            text="W/A/S/D = move  •  Space = stand  •  X = sit  •  Q = shake  •  E = wave  •  Esc = stop",
            anchor="center",
        ).pack(fill="x", pady=(5, 0))

    def _build_custom_command(self, parent):
        box = ttk.LabelFrame(parent, text="Custom Command", style="Card.TLabelframe")
        box.pack(fill="x")

        row = ttk.Frame(box)
        row.pack(fill="x")

        self.command_entry = ttk.Entry(row)
        self.command_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.command_entry.bind("<Return>", lambda e: self.send_custom())

        ttk.Button(row, text="SEND", command=self.send_custom).pack(side="left")

        ttk.Label(
            box,
            text="Examples:  w 0 1    |    w 1 3    |    w 6 2",
        ).pack(anchor="w", pady=(6, 0))

    def _build_monitor(self, parent):
        log_box = ttk.LabelFrame(parent, text="Live Communication Monitor", style="Card.TLabelframe")
        log_box.pack(fill="both", expand=True, pady=(0, 10))

        self.log_text = tk.Text(
            log_box,
            height=20,
            wrap="word",
            font=("Consolas", 9),
            state="disabled",
        )
        self.log_text.pack(side="left", fill="both", expand=True)

        scroll = ttk.Scrollbar(log_box, command=self.log_text.yview)
        scroll.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=scroll.set)

        btns = ttk.Frame(log_box)
        btns.pack(fill="x", pady=(6, 0))

        ttk.Button(btns, text="CLEAR LOG", command=self.clear_log).pack(side="left")
        ttk.Button(btns, text="COPY LOG", command=self.copy_log).pack(side="left", padx=5)

    def _build_settings(self, parent):
        box = ttk.LabelFrame(parent, text="Advanced / Customizable Settings", style="Card.TLabelframe")
        box.pack(fill="x")

        self.settings_entries = {}

        fields = [
            ("Write UUID", "write_uuid"),
            ("Notify UUID", "notify_uuid"),
            ("Alternate Write UUID", "alternate_write_uuid"),
            ("Stop command", "stop_command"),
            ("Reconnect delay (s)", "reconnect_delay"),
        ]

        for label, key in fields:
            row = ttk.Frame(box)
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=label, width=21).pack(side="left")
            entry = ttk.Entry(row)
            entry.insert(0, str(self.cfg[key]))
            entry.pack(side="left", fill="x", expand=True)
            self.settings_entries[key] = entry

        ttk.Checkbutton(
            box,
            text="Automatic reconnect",
            variable=self.auto_reconnect_var,
        ).pack(anchor="w", pady=(5, 2))

        ttk.Button(box, text="SAVE SETTINGS", command=self.save_settings).pack(
            fill="x", pady=(6, 2)
        )

        ttk.Label(
            box,
            text="This controller uses FFE1 for commands and verifies it after connection.\n"
                 "Connection is NAME-FIRST on Windows; address is fallback only.",
            wraplength=350,
        ).pack(anchor="w", pady=(6, 0))

    def _bind_keyboard(self):
        self.root.bind_all("<KeyPress>", self.on_key_press)
        self.root.bind_all("<KeyRelease>", self.on_key_release)

    def on_key_press(self, event):
        if not self.keyboard_var.get():
            return

        # Don't hijack typing into text fields.
        if isinstance(event.widget, (tk.Entry, ttk.Entry, ttk.Combobox, tk.Text)):
            return

        key = event.keysym.lower()

        if key in self.pressed_keys:
            return

        self.pressed_keys.add(key)

        now = time.monotonic() * 1000
        last = self.last_key_time.get(key, 0)
        if now - last < int(self.cfg["key_repeat_guard_ms"]):
            return
        self.last_key_time[key] = now

        actions = {
            "w": lambda: self.move("forward", source="KEY"),
            "a": lambda: self.move("left", source="KEY"),
            "s": lambda: self.move("backward", source="KEY"),
            "d": lambda: self.move("right", source="KEY"),
            "space": lambda: self.stand(source="KEY"),
            "x": lambda: self.sit(source="KEY"),
            "q": lambda: self.shake(source="KEY"),
            "e": lambda: self.wave(source="KEY"),
            "escape": lambda: self.emergency_stop(source="KEY"),
        }

        action = actions.get(key)
        if action:
            action()

    def on_key_release(self, event):
        self.pressed_keys.discard(event.keysym.lower())

    def scan(self):
        self.scan_status.config(text="Scanning BLE devices...")
        self.ble.run(self.ble.scan())

    def connect(self):
        if self.connected:
            return

        self.save_runtime_values()

        name = self.device_var.get().strip()
        address = self.address_var.get().strip()

        self.ble.run(
            self.ble.connect(
                address=address or None,
                name=name or None,
                write_uuid=self.cfg["write_uuid"],
                notify_uuid=self.cfg["notify_uuid"],
                alternate_write_uuid=self.cfg["alternate_write_uuid"],
                auto_reconnect=self.auto_reconnect_var.get(),
                reconnect_delay=int(self.cfg["reconnect_delay"]),
            )
        )

    def disconnect(self):
        self.ble.run(self.ble.disconnect())

    def send(self, command, source="GUI"):
        command = command.strip()
        if not command:
            return

        self.command_history.append(command)
        self.history_index = len(self.command_history)

        self.log("TX", f"[{source}] {command}")
        self.ble.run(self.ble.send(command, self.line_ending_var.get()))

    def stand(self, source="GUI"):
        self.send(self.cfg["stand_command"], source)

    def sit(self, source="GUI"):
        self.send(self.cfg["sit_command"], source)

    def move(self, direction, source="GUI"):
        try:
            steps = max(1, int(self.step_var.get()))
        except Exception:
            steps = 1
            self.step_var.set(1)

        templates = {
            "forward": self.cfg["forward_command"],
            "backward": self.cfg["backward_command"],
            "right": self.cfg["right_command"],
            "left": self.cfg["left_command"],
        }

        command = templates[direction].format(steps=steps)
        self.send(command, source)

    def shake(self, source="GUI"):
        try:
            count = max(1, int(self.gesture_var.get()))
        except Exception:
            count = 1
            self.gesture_var.set(1)
        self.send(self.cfg["shake_command"].format(count=count), source)

    def wave(self, source="GUI"):
        try:
            count = max(1, int(self.gesture_var.get()))
        except Exception:
            count = 1
            self.gesture_var.set(1)
        self.send(self.cfg["wave_command"].format(count=count), source)

    def emergency_stop(self, source="GUI"):
        stop_command = self.cfg.get("stop_command", "").strip()
        if not stop_command:
            self.log(
                "WARN",
                "No emergency-stop command is configured. Set one in Settings "
                "only if your Arduino firmware supports it.",
            )
            return
        self.send(stop_command, source)

    def send_custom(self):
        command = self.command_entry.get().strip()
        if command:
            self.send(command, "CUSTOM")
            self.command_entry.delete(0, "end")

    def save_runtime_values(self):
        try:
            self.cfg["step_count"] = int(self.step_var.get())
        except Exception:
            self.cfg["step_count"] = 1

        try:
            self.cfg["gesture_count"] = int(self.gesture_var.get())
        except Exception:
            self.cfg["gesture_count"] = 1

        self.cfg["line_ending"] = self.line_ending_var.get()
        self.cfg["keyboard_enabled"] = self.keyboard_var.get()
        self.cfg["auto_reconnect"] = self.auto_reconnect_var.get()
        self.cfg["device_name"] = self.device_var.get().strip() or "HC-05"
        if "hc-05" in self.cfg["device_name"].lower():
            self.cfg["address"] = ""
        else:
            self.cfg["address"] = self.address_var.get().strip()

    def save_settings(self):
        self.save_runtime_values()

        for key, entry in self.settings_entries.items():
            value = entry.get().strip()
            if key == "reconnect_delay":
                try:
                    value = max(1, int(value))
                except ValueError:
                    value = 3
                    entry.delete(0, "end")
                    entry.insert(0, "3")
            self.cfg[key] = value

        # Movement/gesture templates remain configurable in the JSON file.
        try:
            save_config_file(self.cfg)
            self.log("SYSTEM", f"Settings saved to {CONFIG_FILE.name}")
            messagebox.showinfo("Settings Saved", f"Saved to:\n{CONFIG_FILE}")
        except Exception as e:
            messagebox.showerror("Save Error", str(e))

    def process_events(self):
        try:
            while True:
                event, data = self.events.get_nowait()

                if event == "scan_started":
                    self.scan_status.config(text="Scanning...")
                elif event == "scan_finished":
                    self.scan_status.config(text=f"Scan complete — {len(self.devices)} device(s).")
                elif event == "scan_result":
                    self.devices = data
                    names = []
                    for item in data:
                        label = f'{item["name"]}    [{item["address"]}]'
                        names.append(label)

                    self.device_combo["values"] = names

                    # Prefer HC-05 by name. Do not populate the address for
                    # HC-05 because connection is intentionally name-first on
                    # Windows and the cached address can be misleading.
                    selected = next(
                        (x for x in data if "hc-05" in (x["name"] or "").lower()),
                        None,
                    )
                    if selected is None and self.device_var.get().strip():
                        selected = next(
                            (x for x in data
                             if x["name"].lower() == self.device_var.get().strip().lower()),
                            None,
                        )
                    if selected is None and data:
                        selected = data[0]

                    if selected:
                        self.device_var.set(selected["name"])
                        if "hc-05" in selected["name"].lower():
                            self.address_var.set("")
                        else:
                            self.address_var.set(selected["address"])

                    self.log("SCAN", f"Found {len(data)} BLE device(s).")

                    for item in data:
                        self.log("SCAN", f'{item["name"]} | {item["address"]}')

                elif event == "connecting":
                    self.status_var.set("Connecting...")
                    self.status_dot.config(fg="#d68910")
                    self.connect_button.config(state="disabled")
                    self.log("SYSTEM", "Connecting to BLE device...")

                elif event == "connected":
                    self.connected = True
                    self.status_var.set(f'Connected: {data["name"]}')
                    self.status_dot.config(fg="#27ae60")
                    self.connect_button.config(state="disabled")
                    self.disconnect_button.config(state="normal")
                    self.device_var.set(data["name"])
                    self.address_var.set(data["address"])
                    self.scan_status.config(
                        text=f'Connected • Write: {data["write_uuid"][:12]}... • Notify: {data["notify_uuid"][:12]}...'
                        if data["notify_uuid"]
                        else f'Connected • Write: {data["write_uuid"][:12]}...'
                    )
                    self.log("SYSTEM", f'Connected to {data["name"]} ({data["address"]})')
                    self.log("BLE", f'Write UUID: {data["write_uuid"]}')
                    self.log("BLE", f'Notify UUID: {data["notify_uuid"] or "None"}')

                elif event == "disconnected":
                    was_connected = self.connected
                    self.connected = False
                    self.status_var.set("Disconnected")
                    self.status_dot.config(fg="#c0392b")
                    self.connect_button.config(state="normal")
                    self.disconnect_button.config(state="disabled")
                    if was_connected:
                        self.log("SYSTEM", "BLE connection lost.")

                elif event == "tx":
                    # Actual TX is already logged by send().
                    pass

                elif event == "rx":
                    self.log("RX", data)

                elif event == "info":
                    self.log("INFO", data)

                elif event == "error":
                    self.log("ERROR", data)
                    if not self.connected:
                        self.status_var.set("Disconnected / Error")
                        self.status_dot.config(fg="#c0392b")
                        self.connect_button.config(state="normal")
                        self.disconnect_button.config(state="disabled")
                    else:
                        self.status_var.set("Error")

        except queue.Empty:
            pass

        self.root.after(80, self.process_events)

    def log(self, direction, text):
        timestamp = time.strftime("%H:%M:%S")
        line = f"{timestamp}  {direction:<6} {text}\n"

        self.log_text.configure(state="normal")
        self.log_text.insert("end", line)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def copy_log(self):
        text = self.log_text.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.log("SYSTEM", "Log copied to clipboard.")

    def on_close(self):
        self.save_runtime_values()
        try:
            save_config_file(self.cfg)
        except Exception:
            pass
        self.ble.shutdown()
        self.root.destroy()


def main():
    if BleakClient is None:
        # Still open the GUI so the user gets a useful dependency message.
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Missing dependency",
            "Bleak is not installed.\n\n"
            "Open PowerShell/CMD and run:\n\n"
            "pip install bleak"
        )
        root.destroy()
        return

    root = tk.Tk()
    app = QuadPodApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
