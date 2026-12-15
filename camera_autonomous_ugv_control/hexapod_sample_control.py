import tkinter as tk
from tkinter import ttk, messagebox
import socket
import struct
import threading


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_IP = "192.168.4.1"
DEFAULT_PORT = 1234

MAGIC = 0xA5

# Command IDs from the ESP32 firmware
COMMANDS = {
    0:  "Standby",
    1:  "Walk Forward",
    2:  "Walk Backward",

    3:  "Walk Right 45°",
    4:  "Walk Right 90°",
    5:  "Walk Right 135°",

    6:  "Walk Left 45°",
    7:  "Walk Left 90°",
    8:  "Walk Left 135°",

    9:  "Fast Walk Forward",
    10: "Fast Walk Backward",

    11: "Rotate Left",
    12: "Rotate Right",

    13: "Climb Forward",
    14: "Climb Backward",

    15: "Body Pitch",
    16: "Body Roll",
    17: "Body Yaw",

    18: "Body Twist",
}


# ============================================================
# UDP CONTROLLER
# ============================================================

class HexapodController:

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(1.0)

        self.ip = DEFAULT_IP
        self.port = DEFAULT_PORT

        self.sequence = 0

        self.last_command = None

    def set_target(self, ip, port):
        self.ip = ip
        self.port = int(port)

    def send_command(self, command_id):

        if command_id not in COMMANDS:
            return False

        # Firmware expects:
        #
        # Byte 0     = 0xA5
        # Byte 1     = command ID
        # Bytes 2-5  = uint32 sequence
        #
        # Little endian:
        # <BBI
        packet = struct.pack(
            "<BBI",
            MAGIC,
            command_id,
            self.sequence
        )

        try:
            self.sock.sendto(
                packet,
                (self.ip, self.port)
            )

            self.last_command = command_id
            self.sequence += 1

            return True

        except Exception as e:
            print("UDP Error:", e)
            return False

    def close(self):
        self.sock.close()


# ============================================================
# TKINTER APPLICATION
# ============================================================

class HexapodGUI:

    def __init__(self, root):

        self.root = root

        self.root.title("Hexapod Controller")
        self.root.geometry("720x760")
        self.root.resizable(False, False)

        self.controller = HexapodController()

        self.build_ui()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.on_close
        )

        # Keyboard control
        self.root.bind("<KeyPress>", self.keyboard_press)
        self.root.bind("<KeyRelease>", self.keyboard_release)

        self.pressed_keys = set()

    # ========================================================
    # UI
    # ========================================================

    def build_ui(self):

        # ----------------------------------------------------
        # HEADER
        # ----------------------------------------------------

        header = ttk.Frame(self.root, padding=10)
        header.pack(fill="x")

        title = ttk.Label(
            header,
            text="HEXAPOD ROBOT CONTROLLER",
            font=("Arial", 18, "bold")
        )

        title.pack()

        subtitle = ttk.Label(
            header,
            text="ESP32 • UDP • 18 Servo Hexapod"
        )

        subtitle.pack()

        # ----------------------------------------------------
        # CONNECTION
        # ----------------------------------------------------

        connection = ttk.LabelFrame(
            self.root,
            text="Connection",
            padding=10
        )

        connection.pack(
            fill="x",
            padx=10,
            pady=5
        )

        ttk.Label(
            connection,
            text="ESP32 IP:"
        ).grid(row=0, column=0, padx=5)

        self.ip_entry = ttk.Entry(
            connection,
            width=18
        )

        self.ip_entry.insert(
            0,
            DEFAULT_IP
        )

        self.ip_entry.grid(
            row=0,
            column=1,
            padx=5
        )

        ttk.Label(
            connection,
            text="UDP Port:"
        ).grid(row=0, column=2, padx=5)

        self.port_entry = ttk.Entry(
            connection,
            width=8
        )

        self.port_entry.insert(
            0,
            str(DEFAULT_PORT)
        )

        self.port_entry.grid(
            row=0,
            column=3,
            padx=5
        )

        self.connect_button = ttk.Button(
            connection,
            text="Set Target",
            command=self.set_target
        )

        self.connect_button.grid(
            row=0,
            column=4,
            padx=10
        )

        self.connection_status = ttk.Label(
            connection,
            text="Target: 192.168.4.1:1234"
        )

        self.connection_status.grid(
            row=1,
            column=0,
            columnspan=5,
            pady=8
        )

        # ----------------------------------------------------
        # MOVEMENT
        # ----------------------------------------------------

        movement = ttk.LabelFrame(
            self.root,
            text="Movement",
            padding=10
        )

        movement.pack(
            fill="x",
            padx=10,
            pady=5
        )

        # Row 1

        ttk.Button(
            movement,
            text="↖ Left 135°",
            command=lambda: self.send(8)
        ).grid(row=0, column=0, padx=4, pady=4)

        ttk.Button(
            movement,
            text="↑ Forward",
            command=lambda: self.send(1)
        ).grid(row=0, column=1, padx=4, pady=4)

        ttk.Button(
            movement,
            text="↗ Right 135°",
            command=lambda: self.send(5)
        ).grid(row=0, column=2, padx=4, pady=4)

        # Row 2

        ttk.Button(
            movement,
            text="← Left 90°",
            command=lambda: self.send(7)
        ).grid(row=1, column=0, padx=4, pady=4)

        ttk.Button(
            movement,
            text="■ STANDBY",
            command=lambda: self.send(0)
        ).grid(row=1, column=1, padx=4, pady=4)

        ttk.Button(
            movement,
            text="→ Right 90°",
            command=lambda: self.send(4)
        ).grid(row=1, column=2, padx=4, pady=4)

        # Row 3

        ttk.Button(
            movement,
            text="↙ Left 45°",
            command=lambda: self.send(6)
        ).grid(row=2, column=0, padx=4, pady=4)

        ttk.Button(
            movement,
            text="↓ Backward",
            command=lambda: self.send(2)
        ).grid(row=2, column=1, padx=4, pady=4)

        ttk.Button(
            movement,
            text="↘ Right 45°",
            command=lambda: self.send(3)
        ).grid(row=2, column=2, padx=4, pady=4)

        # ----------------------------------------------------
        # FAST MOVEMENT
        # ----------------------------------------------------

        fast = ttk.LabelFrame(
            self.root,
            text="Fast Walking",
            padding=10
        )

        fast.pack(
            fill="x",
            padx=10,
            pady=5
        )

        ttk.Button(
            fast,
            text="FAST FORWARD",
            command=lambda: self.send(9)
        ).pack(
            side="left",
            expand=True,
            fill="x",
            padx=5
        )

        ttk.Button(
            fast,
            text="FAST BACKWARD",
            command=lambda: self.send(10)
        ).pack(
            side="left",
            expand=True,
            fill="x",
            padx=5
        )

        # ----------------------------------------------------
        # ROTATION
        # ----------------------------------------------------

        rotation = ttk.LabelFrame(
            self.root,
            text="Rotation",
            padding=10
        )

        rotation.pack(
            fill="x",
            padx=10,
            pady=5
        )

        ttk.Button(
            rotation,
            text="⟲ ROTATE LEFT",
            command=lambda: self.send(11)
        ).pack(
            side="left",
            expand=True,
            fill="x",
            padx=5
        )

        ttk.Button(
            rotation,
            text="ROTATE RIGHT ⟳",
            command=lambda: self.send(12)
        ).pack(
            side="left",
            expand=True,
            fill="x",
            padx=5
        )

        # ----------------------------------------------------
        # CLIMBING
        # ----------------------------------------------------

        climbing = ttk.LabelFrame(
            self.root,
            text="Climbing Gait",
            padding=10
        )

        climbing.pack(
            fill="x",
            padx=10,
            pady=5
        )

        ttk.Button(
            climbing,
            text="CLIMB FORWARD",
            command=lambda: self.send(13)
        ).pack(
            side="left",
            expand=True,
            fill="x",
            padx=5
        )

        ttk.Button(
            climbing,
            text="CLIMB BACKWARD",
            command=lambda: self.send(14)
        ).pack(
            side="left",
            expand=True,
            fill="x",
            padx=5
        )

        # ----------------------------------------------------
        # BODY MOTION
        # ----------------------------------------------------

        body = ttk.LabelFrame(
            self.root,
            text="Body Motion",
            padding=10
        )

        body.pack(
            fill="x",
            padx=10,
            pady=5
        )

        ttk.Button(
            body,
            text="BODY PITCH",
            command=lambda: self.send(15)
        ).grid(
            row=0,
            column=0,
            padx=5,
            pady=5
        )

        ttk.Button(
            body,
            text="BODY ROLL",
            command=lambda: self.send(16)
        ).grid(
            row=0,
            column=1,
            padx=5,
            pady=5
        )

        ttk.Button(
            body,
            text="BODY YAW",
            command=lambda: self.send(17)
        ).grid(
            row=0,
            column=2,
            padx=5,
            pady=5
        )

        ttk.Button(
            body,
            text="BODY TWIST",
            command=lambda: self.send(18)
        ).grid(
            row=0,
            column=3,
            padx=5,
            pady=5
        )

        # ----------------------------------------------------
        # EMERGENCY STOP
        # ----------------------------------------------------

        stop_frame = ttk.Frame(
            self.root,
            padding=10
        )

        stop_frame.pack(
            fill="x"
        )

        stop_button = tk.Button(
            stop_frame,
            text="⚠  STOP / STANDBY  ⚠",
            font=("Arial", 16, "bold"),
            command=lambda: self.send(0),
            height=2
        )

        stop_button.pack(
            fill="x"
        )

        # ----------------------------------------------------
        # STATUS
        # ----------------------------------------------------

        status_frame = ttk.LabelFrame(
            self.root,
            text="Status",
            padding=10
        )

        status_frame.pack(
            fill="x",
            padx=10,
            pady=5
        )

        self.status_label = ttk.Label(
            status_frame,
            text="Ready"
        )

        self.status_label.pack()

        self.packet_label = ttk.Label(
            status_frame,
            text="Last packet: None"
        )

        self.packet_label.pack()

        self.sequence_label = ttk.Label(
            status_frame,
            text="Sequence: 0"
        )

        self.sequence_label.pack()

    # ========================================================
    # SEND COMMAND
    # ========================================================

    def send(self, command_id):

        success = self.controller.send_command(
            command_id
        )

        if success:

            name = COMMANDS[command_id]

            seq = self.controller.sequence - 1

            packet = struct.pack(
                "<BBI",
                MAGIC,
                command_id,
                seq
            )

            self.status_label.config(
                text=f"Command: {name}"
            )

            self.packet_label.config(
                text=f"Packet: {packet.hex(' ').upper()}"
            )

            self.sequence_label.config(
                text=f"Sequence: {self.controller.sequence}"
            )

        else:

            self.status_label.config(
                text="UDP transmission failed"
            )

    # ========================================================
    # TARGET
    # ========================================================

    def set_target(self):

        ip = self.ip_entry.get().strip()
        port = self.port_entry.get().strip()

        try:

            port = int(port)

            self.controller.set_target(
                ip,
                port
            )

            self.connection_status.config(
                text=f"Target: {ip}:{port}"
            )

            self.status_label.config(
                text="Target updated"
            )

        except ValueError:

            messagebox.showerror(
                "Invalid Port",
                "UDP port must be a number."
            )

    # ========================================================
    # KEYBOARD CONTROL
    # ========================================================

    def keyboard_press(self, event):

        key = event.keysym.lower()

        if key in self.pressed_keys:
            return

        self.pressed_keys.add(key)

        controls = {

            "w": 1,
            "s": 2,

            "a": 7,
            "d": 4,

            "q": 8,
            "e": 5,

            "z": 6,
            "c": 3,

            "r": 11,
            "f": 12,

            "t": 13,
            "g": 14,

            "space": 0,
        }

        if key in controls:
            self.send(controls[key])

    def keyboard_release(self, event):

        key = event.keysym.lower()

        self.pressed_keys.discard(key)

    # ========================================================
    # CLOSE
    # ========================================================

    def on_close(self):

        try:
            self.controller.send_command(0)
        except:
            pass

        self.controller.close()

        self.root.destroy()


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    root = tk.Tk()

    app = HexapodGUI(root)

    root.mainloop()