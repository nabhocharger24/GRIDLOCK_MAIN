import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import serial
import serial.tools.list_ports
import threading
import queue
import os
import time


class TXDashboard:

    def __init__(self, root):

        self.root = root

        self.root.title(
            "LoRa Link — TX Ground Station"
        )

        self.root.geometry(
            "1100x700"
        )

        self.ser = None
        self.running = False

        self.selected_file = None
        self.original_filename = ""

        self.file_size = 0

        self.total_chunks = 0
        self.current_chunk = 0
        self.retries = 0

        self.transfer_start = None

        # Queue for ALL serial text responses
        self.rx_queue = queue.Queue()

        self.build_ui()

        self.refresh_ports()

        self.log(
            "TX Dashboard initialized."
        )

        self.log(
            "Waiting for ESP32 TX..."
        )

    # ========================================================
    # UI
    # ========================================================

    def build_ui(self):

        # ----------------------------------------------------
        # Header
        # ----------------------------------------------------

        header = ttk.Frame(
            self.root,
            padding=15
        )

        header.pack(
            fill="x"
        )

        ttk.Label(
            header,
            text="LoRa Link",
            font=("Arial", 20, "bold")
        ).pack(
            side="left"
        )

        ttk.Label(
            header,
            text="   TRANSMITTER",
            font=("Arial", 14, "bold")
        ).pack(
            side="left"
        )

        self.online_label = ttk.Label(
            header,
            text="● OFFLINE"
        )

        self.online_label.pack(
            side="right"
        )

        # ----------------------------------------------------
        # Connection
        # ----------------------------------------------------

        connection = ttk.LabelFrame(
            self.root,
            text="ESP32 TX Connection",
            padding=10
        )

        connection.pack(
            fill="x",
            padx=15,
            pady=5
        )

        ttk.Label(
            connection,
            text="Serial Port:"
        ).pack(
            side="left"
        )

        self.port_box = ttk.Combobox(
            connection,
            width=12,
            state="readonly"
        )

        self.port_box.pack(
            side="left",
            padx=5
        )

        ttk.Button(
            connection,
            text="Refresh",
            command=self.refresh_ports
        ).pack(
            side="left",
            padx=5
        )

        self.connect_button = ttk.Button(
            connection,
            text="Connect",
            command=self.connect
        )

        self.connect_button.pack(
            side="left",
            padx=5
        )

        self.connection_status = ttk.Label(
            connection,
            text="Not connected"
        )

        self.connection_status.pack(
            side="left",
            padx=15
        )

        # ----------------------------------------------------
        # File
        # ----------------------------------------------------

        file_frame = ttk.LabelFrame(
            self.root,
            text="Image / File to Transmit",
            padding=15
        )

        file_frame.pack(
            fill="x",
            padx=15,
            pady=5
        )

        self.file_label = ttk.Label(
            file_frame,
            text="No file selected",
            font=("Arial", 12, "bold")
        )

        self.file_label.pack(
            side="left"
        )

        self.file_size_label = ttk.Label(
            file_frame,
            text=""
        )

        self.file_size_label.pack(
            side="left",
            padx=20
        )

        ttk.Button(
            file_frame,
            text="Select File",
            command=self.select_file
        ).pack(
            side="right"
        )

        # ----------------------------------------------------
        # Transfer
        # ----------------------------------------------------

        transfer = ttk.LabelFrame(
            self.root,
            text="Transfer",
            padding=15
        )

        transfer.pack(
            fill="x",
            padx=15,
            pady=5
        )

        self.status_label = ttk.Label(
            transfer,
            text="WAITING",
            font=("Arial", 14, "bold")
        )

        self.status_label.pack(
            anchor="w"
        )

        self.progress = ttk.Progressbar(
            transfer,
            maximum=100
        )

        self.progress.pack(
            fill="x",
            pady=10
        )

        self.percent_label = ttk.Label(
            transfer,
            text="0%"
        )

        self.percent_label.pack(
            anchor="e"
        )

        # ----------------------------------------------------
        # Statistics
        # ----------------------------------------------------

        stats = ttk.Frame(
            transfer
        )

        stats.pack(
            fill="x",
            pady=10
        )

        self.packet_label = ttk.Label(
            stats,
            text="PACKETS\n0 / 0",
            justify="center"
        )

        self.packet_label.pack(
            side="left",
            expand=True
        )

        self.retry_label = ttk.Label(
            stats,
            text="RETRIES\n0",
            justify="center"
        )

        self.retry_label.pack(
            side="left",
            expand=True
        )

        self.speed_label = ttk.Label(
            stats,
            text="SPEED\n0 KB/s",
            justify="center"
        )

        self.speed_label.pack(
            side="left",
            expand=True
        )

        self.time_label = ttk.Label(
            stats,
            text="TIME\n00:00",
            justify="center"
        )

        self.time_label.pack(
            side="left",
            expand=True
        )

        # ----------------------------------------------------
        # Buttons
        # ----------------------------------------------------

        buttons = ttk.Frame(
            transfer
        )

        buttons.pack(
            fill="x"
        )

        self.start_button = ttk.Button(
            buttons,
            text="START TRANSFER",
            command=self.start_transfer
        )

        self.start_button.pack(
            side="left"
        )

        self.abort_button = ttk.Button(
            buttons,
            text="ABORT",
            command=self.abort_transfer
        )

        self.abort_button.pack(
            side="left",
            padx=10
        )

        # ----------------------------------------------------
        # Log
        # ----------------------------------------------------

        log_frame = ttk.LabelFrame(
            self.root,
            text="TX Log",
            padding=5
        )

        log_frame.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=5
        )

        self.log_box = tk.Text(
            log_frame,
            bg="black",
            fg="white",
            state="disabled"
        )

        self.log_box.pack(
            fill="both",
            expand=True
        )

    # ========================================================
    # LOG
    # ========================================================

    def log(self, message):

        timestamp = time.strftime(
            "%H:%M:%S"
        )

        self.log_box.config(
            state="normal"
        )

        self.log_box.insert(
            "end",
            f"[{timestamp}] {message}\n"
        )

        self.log_box.see("end")

        self.log_box.config(
            state="disabled"
        )

    # ========================================================
    # PORTS
    # ========================================================

    def refresh_ports(self):

        ports = [
            p.device
            for p in serial.tools.list_ports.comports()
        ]

        self.port_box["values"] = ports

        if ports:
            self.port_box.current(0)

        self.log(
            f"Found {len(ports)} serial port(s)."
        )

    # ========================================================
    # CONNECT
    # ========================================================

    def connect(self):

        if self.ser and self.ser.is_open:

            self.running = False

            try:
                self.ser.close()
            except:
                pass

            self.connect_button.config(
                text="Connect"
            )

            self.online_label.config(
                text="● OFFLINE"
            )

            return

        port = self.port_box.get()

        if not port:
            messagebox.showwarning(
                "TX",
                "Select a COM port."
            )
            return

        try:

            self.ser = serial.Serial(
                port,
                115200,
                timeout=0.1
            )

            self.running = True

            self.connect_button.config(
                text="Disconnect"
            )

            self.online_label.config(
                text="● ONLINE"
            )

            self.connection_status.config(
                text=f"Connected to {port}"
            )

            self.log(
                f"Connected to {port} @ 115200"
            )

            threading.Thread(
                target=self.serial_reader,
                daemon=True
            ).start()

        except Exception as e:

            messagebox.showerror(
                "Connection Error",
                str(e)
            )

    # ========================================================
    # SERIAL READER
    # ========================================================

    def serial_reader(self):

        while self.running:

            try:

                line = self.ser.readline()

                if line:

                    text = line.decode(
                        "utf-8",
                        errors="replace"
                    ).strip()

                    if text:

                        self.rx_queue.put(
                            text
                        )

                        self.root.after(
                            0,
                            self.process_message,
                            text
                        )

            except Exception as e:

                if self.running:
                    self.log(
                        f"Serial error: {e}"
                    )

                break

    # ========================================================
    # MESSAGE PROCESSING
    # ========================================================

    def process_message(
        self,
        msg
    ):

        self.log(msg)

        if not msg.startswith(
            "LORA_TX:"
        ):
            return

        data = msg[
            len("LORA_TX:"):
        ]

        if data == "READY":

            self.status_label.config(
                text="READY"
            )

        elif data == "UPLOAD_READY":

            self.status_label.config(
                text="UPLOADING TO ESP32"
            )

        elif data.startswith(
            "UPLOAD_PROGRESS:"
        ):

            parts = data.split(":")

            if len(parts) >= 3:

                received = int(parts[1])
                total = int(parts[2])

                percent = (
                    received /
                    total *
                    100
                    if total else 0
                )

                self.progress["value"] = percent

                self.percent_label.config(
                    text=f"{percent:.1f}%"
                )

        elif data.startswith(
            "UPLOAD_COMPLETE:"
        ):

            self.status_label.config(
                text="UPLOAD COMPLETE"
            )

        elif data.startswith(
            "TRANSFER_BEGIN:"
        ):

            parts = data.split(":")

            if len(parts) >= 4:

                self.total_chunks = int(
                    parts[3]
                )

                self.current_chunk = 0

                self.retries = 0

                self.transfer_start = time.time()

                self.status_label.config(
                    text="TRANSMITTING"
                )

        elif data.startswith(
            "PACKET:"
        ):

            parts = data.split(":")

            if len(parts) >= 5:

                self.current_chunk = int(
                    parts[1]
                )

                self.total_chunks = int(
                    parts[2]
                )

                attempt = int(
                    parts[4]
                )

                self.retries += max(
                    0,
                    attempt - 1
                )

                if self.total_chunks:

                    percent = (
                        self.current_chunk /
                        self.total_chunks *
                        100
                    )

                    self.progress["value"] = percent

                    self.percent_label.config(
                        text=f"{percent:.1f}%"
                    )

                self.packet_label.config(
                    text=(
                        "PACKETS\n"
                        f"{self.current_chunk} / "
                        f"{self.total_chunks}"
                    )
                )

                self.retry_label.config(
                    text=(
                        "RETRIES\n"
                        f"{self.retries}"
                    )
                )

                self.update_speed()

        elif data.startswith(
            "RETRY:"
        ):

            self.retries += 1

            self.retry_label.config(
                text=(
                    "RETRIES\n"
                    f"{self.retries}"
                )
            )

        elif data.startswith(
            "COMPLETE:"
        ):

            self.progress["value"] = 100

            self.percent_label.config(
                text="100%"
            )

            self.status_label.config(
                text="TRANSFER COMPLETE"
            )

            self.log(
                "✓ Transfer completed successfully."
            )

        elif data.startswith(
            "ERROR:"
        ):

            self.status_label.config(
                text="ERROR"
            )

    # ========================================================
    # SPEED
    # ========================================================

    def update_speed(self):

        if not self.transfer_start:
            return

        elapsed = (
            time.time() -
            self.transfer_start
        )

        if elapsed <= 0:
            return

        bytes_sent = min(
            self.current_chunk * 200,
            self.file_size
        )

        speed = (
            bytes_sent /
            1024 /
            elapsed
        )

        self.speed_label.config(
            text=(
                "SPEED\n"
                f"{speed:.2f} KB/s"
            )
        )

        self.time_label.config(
            text=(
                "TIME\n"
                f"{int(elapsed)//60:02d}:"
                f"{int(elapsed)%60:02d}"
            )
        )

    # ========================================================
    # SELECT FILE
    # ========================================================

    def select_file(self):

        path = filedialog.askopenfilename(
            title="Select file"
        )

        if not path:
            return

        self.selected_file = path

        self.original_filename = os.path.basename(
            path
        )

        self.file_size = os.path.getsize(
            path
        )

        self.file_label.config(
            text=self.original_filename
        )

        self.file_size_label.config(
            text=f"Size: {self.file_size / 1024:.1f} KB"
        )

        self.log(
            f"Selected: {path}"
        )

    # ========================================================
    # WAIT FOR MESSAGE
    # ========================================================

    def wait_for_message(
        self,
        expected,
        timeout=10
    ):

        deadline = time.time() + timeout

        while time.time() < deadline:

            try:

                msg = self.rx_queue.get(
                    timeout=0.1
                )

                if expected in msg:
                    return msg

            except queue.Empty:
                pass

        return None

    # ========================================================
    # WAIT FOR UPLOAD ACK
    # ========================================================

    def wait_for_upload_ack(
            self,
            expected,
            timeout=10
    ):

        deadline = time.time() + timeout

        while time.time() < deadline:

            try:

                msg = self.rx_queue.get(
                    timeout=0.1
                )

                self.log(msg)

                if msg.startswith(
                        "LORA_TX:UPLOAD_ACK:"
                ):

                    try:

                        received = int(
                            msg.split(":")[-1]
                        )

                        if received == expected:
                            return True

                    except ValueError:
                        pass

            except queue.Empty:
                pass

        return False
    # ========================================================
    # START TRANSFER
    # ========================================================

    def start_transfer(self):

        if not self.ser or not self.ser.is_open:

            messagebox.showwarning(
                "TX",
                "Connect TX ESP32 first."
            )

            return

        if not self.selected_file:

            messagebox.showwarning(
                "TX",
                "Select a file first."
            )

            return

        threading.Thread(
            target=self.transfer_worker,
            daemon=True
        ).start()

    # ========================================================
    # TRANSFER WORKER
    # ========================================================

    def transfer_worker(self):

        try:

            self.root.after(
                0,
                lambda: self.status_label.config(
                    text="UPLOADING..."
                )
            )

            # Clear stale responses
            while not self.rx_queue.empty():

                try:
                    self.rx_queue.get_nowait()
                except queue.Empty:
                    break

            # ------------------------------------------------
            # UPLOAD COMMAND
            # ------------------------------------------------

            command = (
                f"UPLOAD:"
                f"{self.original_filename}:"
                f"{self.file_size}\n"
            )

            self.ser.write(
                command.encode()
            )

            self.ser.flush()

            self.log(
                "Upload requested."
            )

            # ------------------------------------------------
            # WAIT FOR UPLOAD READY
            # ------------------------------------------------

            ready = self.wait_for_message(
                "LORA_TX:UPLOAD_READY",
                10
            )

            if not ready:

                self.log(
                    "ERROR: ESP32 did not respond with UPLOAD_READY."
                )

                self.root.after(
                    0,
                    lambda: self.status_label.config(
                        text="UPLOAD FAILED"
                    )
                )

                return

            # ------------------------------------------------
            # SEND BINARY
            # ------------------------------------------------

            # ------------------------------------------------
            # SEND BINARY WITH ACK
            # ------------------------------------------------

            sent = 0

            self.log(
                "Sending binary file to ESP32..."
            )

            with open(
                    self.selected_file,
                    "rb"
            ) as f:

                while True:

                    block = f.read(256)

                    if not block:
                        break

                    # --------------------------------------------
                    # Send one block
                    # --------------------------------------------

                    self.ser.write(block)
                    self.ser.flush()

                    # --------------------------------------------
                    # Wait for ESP32 ACK
                    # --------------------------------------------

                    expected = sent + len(block)

                    ack = self.wait_for_upload_ack(
                        expected,
                        10
                    )

                    if not ack:
                        self.log(
                            f"ERROR: Upload ACK timeout at "
                            f"{expected}/{self.file_size}"
                        )

                        self.root.after(
                            0,
                            lambda: self.status_label.config(
                                text="UPLOAD FAILED"
                            )
                        )

                        return

                    sent = expected

                    percent = (
                            sent /
                            self.file_size *
                            100
                    )

                    self.root.after(
                        0,
                        lambda p=percent:
                        self.progress.configure(
                            value=p
                        )
                    )

                    self.root.after(
                        0,
                        lambda p=percent:
                        self.percent_label.config(
                            text=f"{p:.1f}%"
                        )
                    )

            self.log(
                "✓ All binary data acknowledged by ESP32."
            )
            # ------------------------------------------------
            # WAIT FOR UPLOAD COMPLETE
            # ------------------------------------------------

            complete = self.wait_for_message(
                "LORA_TX:UPLOAD_COMPLETE",
                30
            )

            if not complete:

                self.log(
                    "ERROR: Upload completion not received."
                )

                self.root.after(
                    0,
                    lambda: self.status_label.config(
                        text="UPLOAD FAILED"
                    )
                )

                return

            self.log(
                "✓ File stored in TX ESP32."
            )

            # ------------------------------------------------
            # START LORA
            # ------------------------------------------------

            time.sleep(0.2)

            start_command = (
                f"START:"
                f"{self.original_filename}\n"
            )

            self.ser.write(
                start_command.encode()
            )

            self.ser.flush()

            self.log(
                "LoRa transmission started."
            )

        except Exception as e:

            self.log(
                f"Transfer error: {e}"
            )

            self.root.after(
                0,
                lambda: self.status_label.config(
                    text="ERROR"
                )
            )

    # ========================================================
    # ABORT
    # ========================================================

    def abort_transfer(self):

        if self.ser and self.ser.is_open:

            try:

                self.ser.write(
                    b"ABORT\n"
                )

                self.ser.flush()

                self.log(
                    "Abort requested."
                )

            except Exception as e:

                self.log(
                    f"Abort error: {e}"
                )


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    root = tk.Tk()

    app = TXDashboard(root)

    root.mainloop()