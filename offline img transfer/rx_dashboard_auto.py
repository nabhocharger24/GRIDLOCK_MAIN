import json
import os
import queue
import re
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox

import serial
import serial.tools.list_ports


# ============================================================
# LoRa Link RX Dashboard - FIXED
#
# COM10 = RX ESP32
# 115200 baud
#
# Important design:
# - One worker thread owns COM10.
# - No LIST_FILE polling while extracting.
# - A mission is extracted ONLY after BOTH image + JSON exist.
# - Image and JSON are saved atomically into:
#       E:\ECHO\docs\received\<mission_id>\
#           image.<ext>
#           metadata.json
# - ESP32 copies are deleted only after PC verification.
# ============================================================

RX_PORT_DEFAULT = "COM10"
BAUD = 115200

PC_ROOT = Path(r"E:\ECHO\docs\received")
STATE_FILE = PC_ROOT / "rx_state.json"

MISSION_RE = re.compile(
    r"^(LL-\d{8}-\d{6}-[A-Za-z0-9]{4})\."
    r"(json|jpg|jpeg|png|bmp|webp)$",
    re.IGNORECASE,
)

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}


class RXDashboard:

    def __init__(self, root):
        self.root = root
        self.root.title("LoRa Link — RX Mission Dashboard")
        self.root.geometry("1050x760")
        self.root.minsize(900, 650)

        self.ser = None
        self.running = False
        self.worker_thread = None
        self.stop_event = threading.Event()
        self.command_lock = threading.Lock()

        self.state = self.load_state()

        self.files = {}
        self.current_mission = None
        self.current_file = None
        self.current_total = 0
        self.current_received = 0
        self.rssi = "---"
        self.snr = "---"

        self.build_ui()
        self.refresh_ports()

        self.log("RX Dashboard initialized.")
        self.log(f"Permanent PC storage: {PC_ROOT}")
        self.log("Only COM10 should be used for the RX ESP32.")
        self.log("Pair-gated automatic extraction is enabled.")

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ========================================================
    # STATE
    # ========================================================

    def load_state(self):
        try:
            PC_ROOT.mkdir(parents=True, exist_ok=True)

            if STATE_FILE.exists():
                with STATE_FILE.open("r", encoding="utf-8") as f:
                    data = json.load(f)

                if isinstance(data, dict):
                    return data

        except Exception:
            pass

        return {"completed_missions": {}}

    def save_state(self):
        PC_ROOT.mkdir(parents=True, exist_ok=True)

        temp = STATE_FILE.with_suffix(".tmp")

        with temp.open("w", encoding="utf-8") as f:
            json.dump(
                self.state,
                f,
                indent=2,
                ensure_ascii=False
            )

        os.replace(temp, STATE_FILE)

    # ========================================================
    # UI
    # ========================================================

    def build_ui(self):

        style = ttk.Style()

        try:
            style.theme_use("clam")
        except Exception:
            pass

        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")

        ttk.Label(
            top,
            text="RX ESP32:"
        ).pack(side="left")

        self.port_box = ttk.Combobox(
            top,
            width=12,
            state="readonly"
        )
        self.port_box.pack(side="left", padx=6)

        ttk.Button(
            top,
            text="Refresh",
            command=self.refresh_ports
        ).pack(side="left")

        self.connect_button = ttk.Button(
            top,
            text="CONNECT",
            command=self.connect
        )
        self.connect_button.pack(side="left", padx=6)

        self.status_label = ttk.Label(
            top,
            text="DISCONNECTED",
            font=("Arial", 15, "bold")
        )
        self.status_label.pack(side="right")

        # ----------------------------------------------------
        # Mission / transfer panel
        # ----------------------------------------------------

        info = ttk.LabelFrame(
            self.root,
            text="Mission / Transfer",
            padding=12
        )
        info.pack(fill="x", padx=10, pady=5)

        self.mission_label = ttk.Label(
            info,
            text="Mission: ---",
            font=("Arial", 12, "bold")
        )
        self.mission_label.grid(
            row=0, column=0, columnspan=2,
            sticky="w", pady=3
        )

        self.file_label = ttk.Label(
            info,
            text="File: ---"
        )
        self.file_label.grid(
            row=1, column=0,
            sticky="w", pady=3
        )

        self.size_label = ttk.Label(
            info,
            text="Size: ---"
        )
        self.size_label.grid(
            row=1, column=1,
            sticky="w", padx=35
        )

        self.packet_label = ttk.Label(
            info,
            text="Packets: ---"
        )
        self.packet_label.grid(
            row=2, column=0,
            sticky="w", pady=3
        )

        self.radio_label = ttk.Label(
            info,
            text="RSSI: ---    SNR: ---"
        )
        self.radio_label.grid(
            row=2, column=1,
            sticky="w", padx=35
        )

        self.progress = ttk.Progressbar(
            info,
            orient="horizontal",
            mode="determinate",
            maximum=100
        )
        self.progress.grid(
            row=3, column=0, columnspan=2,
            sticky="ew", pady=(12, 3)
        )

        self.percent_label = ttk.Label(
            info,
            text="0%"
        )
        self.percent_label.grid(
            row=4, column=0,
            sticky="w"
        )

        self.pc_label = ttk.Label(
            info,
            text=f"PC storage: {PC_ROOT}"
        )
        self.pc_label.grid(
            row=4, column=1,
            sticky="w", padx=35
        )

        info.columnconfigure(0, weight=1)
        info.columnconfigure(1, weight=1)

        # ----------------------------------------------------
        # Metadata
        # ----------------------------------------------------

        meta_frame = ttk.LabelFrame(
            self.root,
            text="Latest Mission Metadata",
            padding=10
        )
        meta_frame.pack(
            fill="x",
            padx=10,
            pady=5
        )

        self.metadata_text = tk.Text(
            meta_frame,
            height=8,
            wrap="word"
        )
        self.metadata_text.pack(fill="x")
        self.metadata_text.configure(state="disabled")

        # ----------------------------------------------------
        # Log
        # ----------------------------------------------------

        log_frame = ttk.LabelFrame(
            self.root,
            text="RX Log",
            padding=10
        )
        log_frame.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=5
        )

        self.log_text = tk.Text(
            log_frame,
            wrap="none",
            height=15
        )
        self.log_text.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            log_frame,
            orient="vertical",
            command=self.log_text.yview
        )
        scrollbar.pack(side="right", fill="y")

        self.log_text.configure(
            yscrollcommand=scrollbar.set
        )

    # ========================================================
    # SAFE UI HELPERS
    # ========================================================

    def ui(self, fn):
        try:
            self.root.after(0, fn)
        except Exception:
            pass

    def set_status(self, text):
        self.ui(
            lambda: self.status_label.config(text=text)
        )

    def log(self, text):
        timestamp = time.strftime("%H:%M:%S")
        line = f"[{timestamp}] {text}\n"

        def write():
            self.log_text.insert("end", line)
            self.log_text.see("end")

        self.ui(write)

    def set_metadata(self, data):
        pretty = json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        )

        def update():
            self.metadata_text.configure(state="normal")
            self.metadata_text.delete("1.0", "end")
            self.metadata_text.insert("1.0", pretty)
            self.metadata_text.configure(state="disabled")

        self.ui(update)

    # ========================================================
    # PORTS
    # ========================================================

    def refresh_ports(self):
        ports = [
            p.device
            for p in serial.tools.list_ports.comports()
        ]

        if RX_PORT_DEFAULT in ports:
            ports.remove(RX_PORT_DEFAULT)
            ports.insert(0, RX_PORT_DEFAULT)

        self.port_box["values"] = ports

        if ports:
            self.port_box.set(ports[0])

    # ========================================================
    # CONNECT
    # ========================================================

    def connect(self):

        if self.ser and self.ser.is_open:
            self.disconnect()
            return

        port = self.port_box.get().strip()

        if not port:
            messagebox.showwarning(
                "RX",
                "Select COM10 first."
            )
            return

        try:
            self.ser = serial.Serial(
                port=port,
                baudrate=BAUD,
                timeout=0.1,
                write_timeout=5
            )

            # Allow ESP32 reset output to settle.
            time.sleep(1.5)

            self.running = True
            self.stop_event.clear()

            self.connect_button.config(
                text="DISCONNECT"
            )

            self.set_status("CONNECTED / SCANNING")
            self.log(f"Connected to {port} @ {BAUD}.")
            self.log("Serial worker owns COM10.")

            self.worker_thread = threading.Thread(
                target=self.worker,
                daemon=True
            )
            self.worker_thread.start()

        except Exception as e:
            self.ser = None
            messagebox.showerror(
                "RX connection error",
                str(e)
            )

    # ========================================================
    # DISCONNECT
    # ========================================================

    def disconnect(self):

        self.running = False
        self.stop_event.set()

        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass

        self.ser = None
        self.connect_button.config(
            text="CONNECT"
        )
        self.set_status("DISCONNECTED")
        self.log("Disconnected.")

    # ========================================================
    # SERIAL WRITE
    # Only the worker calls this.
    # ========================================================

    def send_command(self, command):
        if not self.ser or not self.ser.is_open:
            return False

        try:
            self.ser.write(
                (command + "\n").encode("utf-8")
            )
            self.ser.flush()
            return True

        except Exception as e:
            self.log(f"Serial write error: {e}")
            return False

    # ========================================================
    # SERIAL READ LINE
    # ========================================================

    def read_line(self, timeout=1.0):
        if not self.ser or not self.ser.is_open:
            return None

        deadline = time.time() + timeout

        while time.time() < deadline:
            if self.stop_event.is_set():
                return None

            try:
                raw = self.ser.readline()

                if not raw:
                    continue

                try:
                    return raw.decode(
                        "utf-8",
                        errors="replace"
                    ).strip()

                except Exception:
                    return ""

            except Exception as e:
                self.log(f"Serial read error: {e}")
                return None

        return None

    # ========================================================
    # WORKER
    #
    # ONE owner of COM10.
    # No other thread sends LIST_FILE / GET_FILE / DELETE.
    # ========================================================

    def worker(self):

        # Give boot text a chance to arrive.
        boot_deadline = time.time() + 3

        while time.time() < boot_deadline:
            msg = self.read_line(0.2)

            if msg:
                self.process_status_line(msg)

        next_scan = 0.0

        while self.running and not self.stop_event.is_set():

            now = time.time()

            if now < next_scan:
                msg = self.read_line(0.15)

                if msg:
                    self.process_status_line(msg)

                continue

            # ------------------------------------------------
            # SCAN
            # ------------------------------------------------
            self.set_status("SCANNING")
            self.log("Scanning /received for complete mission pairs...")

            files = self.scan_files()

            if files is None:
                time.sleep(1)
                next_scan = time.time() + 2
                continue

            self.files = files

            missions = self.find_complete_missions(files)

            if not missions:
                self.set_status("WAITING FOR MISSION")
                next_scan = time.time() + 2
                continue

            # ------------------------------------------------
            # Process one complete mission at a time.
            # ------------------------------------------------
            mission_id, image_name, json_name = missions[0]

            if mission_id in self.state.get(
                "completed_missions", {}
            ):
                # If state says complete but files still exist,
                # don't repeatedly extract. Leave them for manual
                # inspection rather than deleting automatically.
                self.log(
                    f"Mission {mission_id} is already in PC state; "
                    "skipping."
                )
                next_scan = time.time() + 5
                continue

            self.process_mission(
                mission_id,
                image_name,
                json_name
            )

            # Give the serial buffer and filesystem a moment to settle.
            time.sleep(0.5)
            next_scan = time.time() + 1

    # ========================================================
    # LIST FILES
    # ========================================================

    def scan_files(self):

        if not self.send_command("LIST_FILE"):
            return None

        files = {}

        deadline = time.time() + 3

        while time.time() < deadline:

            msg = self.read_line(0.2)

            if not msg:
                continue

            self.process_status_line(msg)

            if msg == "LORA_RX:LIST_END":
                return files

            if msg.startswith("LORA_RX:FILE_INFO:"):

                payload = msg[
                    len("LORA_RX:FILE_INFO:"):
                ]

                parts = payload.rsplit(":", 1)

                if len(parts) != 2:
                    continue

                filename, size_text = parts

                try:
                    size = int(size_text)
                except ValueError:
                    continue

                files[filename] = size

        # Older firmware did not emit LIST_END.
        # If FILE_INFO was received, accept the scan.
        if files:
            return files

        return files

    # ========================================================
    # MISSION PAIR DISCOVERY
    #
    # Pair is valid only when both files exist and are nonzero.
    # We also require the same mission ID.
    # ========================================================

    def find_complete_missions(self, files):

        pairs = {}

        for filename, size in files.items():

            m = MISSION_RE.match(filename)

            if not m:
                continue

            mission_id = m.group(1)
            ext = "." + m.group(2).lower()

            entry = pairs.setdefault(
                mission_id,
                {}
            )

            if ext == ".json":
                entry["json"] = filename
                entry["json_size"] = size

            elif ext in IMAGE_EXTENSIONS:
                entry["image"] = filename
                entry["image_size"] = size

        complete = []

        for mission_id, entry in pairs.items():

            if (
                "image" in entry and
                "json" in entry and
                entry.get("image_size", 0) > 0 and
                entry.get("json_size", 0) > 0
            ):
                complete.append(
                    (
                        mission_id,
                        entry["image"],
                        entry["json"]
                    )
                )

        # Oldest-ish mission ID first because IDs contain timestamp.
        complete.sort(key=lambda x: x[0])

        return complete

    # ========================================================
    # PROCESS MISSION
    # ========================================================

    def process_mission(
        self,
        mission_id,
        image_name,
        json_name
    ):

        self.current_mission = mission_id

        self.set_status("PAIR COMPLETE — EXTRACTING")
        self.log("")
        self.log("=" * 60)
        self.log(f"PAIR READY: {mission_id}")
        self.log(f"Image: {image_name}")
        self.log(f"JSON : {json_name}")
        self.log("No LIST_FILE polling will occur during extraction.")

        mission_dir = PC_ROOT / mission_id
        mission_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        # ----------------------------------------------------
        # Extract image
        # ----------------------------------------------------
        image_dest = mission_dir / (
            "image" + Path(image_name).suffix.lower()
        )

        if not self.extract_file(
            image_name,
            image_dest
        ):
            self.log("ERROR: Image extraction failed.")
            self.set_status("EXTRACTION FAILED")
            return

        # ----------------------------------------------------
        # Extract JSON
        # ----------------------------------------------------
        json_temp = mission_dir / "metadata.download"

        if not self.extract_file(
            json_name,
            json_temp
        ):
            self.log("ERROR: JSON extraction failed.")
            self.set_status("EXTRACTION FAILED")
            return

        # ----------------------------------------------------
        # Validate JSON
        # ----------------------------------------------------
        try:
            with json_temp.open(
                "r",
                encoding="utf-8"
            ) as f:
                metadata = json.load(f)

            if not isinstance(metadata, dict):
                raise ValueError("JSON root is not an object.")

        except Exception as e:
            self.log(f"ERROR: Invalid metadata JSON: {e}")
            self.set_status("JSON VALIDATION FAILED")
            return

        # Verify mission ID if present.
        embedded_id = metadata.get("mission_id")

        if embedded_id and embedded_id != mission_id:
            self.log(
                "ERROR: mission_id mismatch: "
                f"JSON={embedded_id}, filename={mission_id}"
            )
            self.set_status("MISSION ID MISMATCH")
            return

        # Verify image filename if present.
        embedded_image = metadata.get("image_filename")

        if embedded_image and embedded_image != image_name:
            self.log(
                "WARNING: JSON image_filename differs from "
                f"received filename ({embedded_image} != {image_name})."
            )

        json_dest = mission_dir / "metadata.json"
        os.replace(json_temp, json_dest)

        # ----------------------------------------------------
        # Verify PC files
        # ----------------------------------------------------
        image_size = image_dest.stat().st_size
        json_size = json_dest.stat().st_size

        expected_image = self.files.get(image_name)
        expected_json = self.files.get(json_name)

        if expected_image is not None and image_size != expected_image:
            self.log(
                f"ERROR: PC image size mismatch: "
                f"{image_size} != {expected_image}"
            )
            return

        if expected_json is not None and json_size != expected_json:
            self.log(
                f"ERROR: PC JSON size mismatch: "
                f"{json_size} != {expected_json}"
            )
            return

        self.log(
            f"✓ PC image verified: {image_name} "
            f"({image_size:,} bytes)"
        )
        self.log(
            f"✓ PC JSON verified: {json_name} "
            f"({json_size:,} bytes)"
        )

        self.set_metadata(metadata)

        # ----------------------------------------------------
        # Delete ESP32 pair
        # ----------------------------------------------------
        self.set_status("PC VERIFIED — CLEANING ESP32")

        self.log(
            f"Both files verified on PC. "
            f"Deleting ESP32 mission {mission_id}..."
        )

        if not self.delete_mission(mission_id):
            self.log(
                "ERROR: ESP32 deletion was not confirmed. "
                "PC files are kept."
            )
            self.set_status("DELETE NOT CONFIRMED")
            return

        # ----------------------------------------------------
        # Persistent state
        # ----------------------------------------------------
        self.state.setdefault(
            "completed_missions",
            {}
        )

        self.state["completed_missions"][mission_id] = {
            "completed_at": time.strftime(
                "%Y-%m-%dT%H:%M:%S"
            ),
            "image": str(image_dest),
            "metadata": str(json_dest),
            "image_filename": image_name,
            "json_filename": json_name,
            "image_size": image_size,
            "json_size": json_size,
        }

        self.save_state()

        self.set_status("MISSION COMPLETE")
        self.log(f"✓ MISSION COMPLETE: {mission_id}")
        self.log(f"  Laptop image: {image_dest}")
        self.log(f"  Laptop JSON : {json_dest}")
        self.log("  ESP32 LittleFS copies deleted successfully.")
        self.log("=" * 60)

    # ========================================================
    # EXTRACT FILE
    #
    # The worker owns COM10 during this entire operation.
    # ========================================================

    def extract_file(self, filename, destination):

        self.current_file = filename
        self.set_status(f"EXTRACTING {filename}")

        self.log(f"Requesting extraction: {filename}")

        # Remove stale destination.
        try:
            if destination.exists():
                destination.unlink()
        except Exception:
            pass

        if not self.send_command(
            f"GET_FILE:{filename}"
        ):
            return False

        # ----------------------------------------------------
        # FILE_BEGIN
        # ----------------------------------------------------
        deadline = time.time() + 5
        file_size = None

        while time.time() < deadline:

            msg = self.read_line(0.2)

            if not msg:
                continue

            self.process_status_line(msg)

            prefix = "LORA_RX:FILE_BEGIN:"

            if msg.startswith(prefix):

                payload = msg[len(prefix):]
                parts = payload.rsplit(":", 1)

                if len(parts) != 2:
                    continue

                begin_name, size_text = parts

                if begin_name != filename:
                    self.log(
                        f"WARNING: unexpected FILE_BEGIN "
                        f"{begin_name}"
                    )
                    continue

                try:
                    file_size = int(size_text)
                except ValueError:
                    return False

                break

            if msg.startswith("LORA_RX:ERROR:"):
                return False

        if file_size is None:
            self.log(
                f"ERROR: No FILE_BEGIN for {filename}"
            )
            return False

        # ----------------------------------------------------
        # READY_BINARY
        # ----------------------------------------------------
        if not self.send_command("READY_BINARY"):
            return False

        self.log(
            f"Receiving raw binary: {filename} "
            f"({file_size:,} bytes)"
        )

        # Serial timeout must be finite while receiving.
        old_timeout = self.ser.timeout

        try:
            self.ser.timeout = 1.0

            temp = destination.with_suffix(
                destination.suffix + ".part"
            )

            temp.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            received = 0

            with temp.open("wb") as f:

                while received < file_size:

                    if self.stop_event.is_set():
                        return False

                    remaining = file_size - received

                    chunk = self.ser.read(
                        min(4096, remaining)
                    )

                    if not chunk:
                        continue

                    # Never allow the raw binary stream to exceed
                    # the announced file size.
                    if len(chunk) > remaining:
                        chunk = chunk[:remaining]

                    f.write(chunk)
                    received += len(chunk)

                    percent = (
                        received / file_size * 100
                        if file_size else 100
                    )

                    self.ui(
                        lambda p=percent:
                        self.progress.configure(
                            value=p
                        )
                    )

                    self.ui(
                        lambda p=percent:
                        self.percent_label.config(
                            text=f"{p:.1f}%"
                        )
                    )

            if received != file_size:
                self.log(
                    f"ERROR: binary size mismatch "
                    f"{received} != {file_size}"
                )
                try:
                    temp.unlink()
                except Exception:
                    pass
                return False

            # ------------------------------------------------
            # FILE_END
            #
            # The firmware sends FILE_END after a newline.
            # Drain until that textual frame is seen.
            # ------------------------------------------------
            end_deadline = time.time() + 5
            end_seen = False

            while time.time() < end_deadline:

                msg = self.read_line(0.2)

                if not msg:
                    continue

                self.process_status_line(msg)

                expected_prefix = (
                    "LORA_RX:FILE_END:"
                    + filename
                    + ":"
                )

                if msg.startswith(expected_prefix):

                    try:
                        sent = int(
                            msg.rsplit(":", 1)[1]
                        )
                    except ValueError:
                        sent = -1

                    if sent != file_size:
                        self.log(
                            f"ERROR: FILE_END size "
                            f"{sent} != {file_size}"
                        )
                        return False

                    end_seen = True
                    break

            if not end_seen:
                self.log(
                    f"ERROR: FILE_END not received for {filename}"
                )
                return False

            os.replace(temp, destination)

            self.log(
                f"✓ PC copy verified: {filename} "
                f"({file_size:,} bytes)"
            )

            return True

        finally:
            self.ser.timeout = old_timeout

    # ========================================================
    # DELETE MISSION
    # ========================================================

    def delete_mission(self, mission_id):

        if not self.send_command(
            f"DELETE_MISSION:{mission_id}"
        ):
            return False

        deadline = time.time() + 5

        while time.time() < deadline:

            msg = self.read_line(0.2)

            if not msg:
                continue

            self.process_status_line(msg)

            if msg == (
                f"LORA_RX:DELETE_OK:{mission_id}"
            ):
                return True

            if msg.startswith(
                "LORA_RX:ERROR:DELETE_FAILED:"
            ):
                return False

        return False

    # ========================================================
    # STATUS LINE PROCESSOR
    # ========================================================

    def process_status_line(self, msg):

        if not msg:
            return

        self.log(msg)

        if not msg.startswith("LORA_RX:"):
            return

        data = msg[len("LORA_RX:"):]

        # ----------------------------------------------------
        # RADIO
        # ----------------------------------------------------
        if data.startswith("RADIO:"):

            parts = data.split(":")

            if len(parts) >= 3:
                self.rssi = parts[1]
                self.snr = parts[2]

                self.ui(
                    lambda: self.radio_label.config(
                        text=(
                            f"RSSI: {self.rssi} dBm    "
                            f"SNR: {self.snr} dB"
                        )
                    )
                )

        # ----------------------------------------------------
        # TRANSFER BEGIN
        # ----------------------------------------------------
        elif data.startswith("TRANSFER_BEGIN:"):

            parts = data.split(":")

            if len(parts) >= 4:

                try:
                    self.current_file = parts[1]
                    self.current_total = int(parts[3])
                    self.current_received = 0

                    if self.current_file.startswith("LL-"):
                        self.current_mission = (
                            self.current_file.rsplit(".", 1)[0]
                        )

                    self.ui(
                        lambda: self.mission_label.config(
                            text=(
                                f"Mission: "
                                f"{self.current_mission or '---'}"
                            )
                        )
                    )

                    self.ui(
                        lambda: self.file_label.config(
                            text=f"File: {self.current_file}"
                        )
                    )

                    self.ui(
                        lambda: self.packet_label.config(
                            text=(
                                f"Packets: "
                                f"0 / {self.current_total}"
                            )
                        )
                    )

                except ValueError:
                    pass

        # ----------------------------------------------------
        # PROGRESS
        # ----------------------------------------------------
        elif data.startswith("PROGRESS:"):

            parts = data.split(":")

            if len(parts) >= 5:

                try:
                    received_chunks = int(parts[1])
                    total_chunks = int(parts[2])
                    received_bytes = int(parts[3])
                    total_bytes = int(parts[4])

                    percent = (
                        received_chunks / total_chunks * 100
                        if total_chunks else 0
                    )

                    self.ui(
                        lambda p=percent:
                        self.progress.configure(value=p)
                    )

                    self.ui(
                        lambda p=percent:
                        self.percent_label.config(
                            text=f"{p:.1f}%"
                        )
                    )

                    self.ui(
                        lambda rc=received_chunks,
                               tc=total_chunks:
                        self.packet_label.config(
                            text=f"Packets: {rc} / {tc}"
                        )
                    )

                    self.ui(
                        lambda rb=received_bytes,
                               tb=total_bytes:
                        self.size_label.config(
                            text=(
                                f"Received: "
                                f"{rb:,} / {tb:,} bytes"
                            )
                        )
                    )

                except ValueError:
                    pass

        # ----------------------------------------------------
        # COMPLETE
        # ----------------------------------------------------
        elif data.startswith("COMPLETE:"):

            self.ui(
                lambda: self.progress.configure(value=100)
            )

            self.ui(
                lambda: self.percent_label.config(text="100%")
            )

        # ----------------------------------------------------
        # SAVED
        # ----------------------------------------------------
        elif data.startswith("SAVED:"):
            pass

        # ----------------------------------------------------
        # EXTRACT
        # ----------------------------------------------------
        elif data.startswith("EXTRACT_BEGIN:"):
            self.set_status("EXTRACTING")

        elif data.startswith("EXTRACT_END:"):
            pass

        elif data.startswith("DELETE_OK:"):
            self.set_status("ESP32 COPY DELETED")

        elif data.startswith("ERROR:"):
            self.set_status("ERROR")

    # ========================================================
    # CLOSE
    # ========================================================

    def on_close(self):

        self.running = False
        self.stop_event.set()

        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass

        self.ser = None
        self.root.destroy()


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    root = tk.Tk()
    app = RXDashboard(root)
    root.mainloop()
