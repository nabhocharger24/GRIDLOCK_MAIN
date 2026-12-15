"""
==============================================================================
Unified Audio & Video Streaming Client with Real-Time Face Detection
File: face.py
Hardware: Seeed Studio XIAO ESP32S3 Sense
Dependencies: opencv-python, numpy, requests, sounddevice

Features:
  - Video: Connects to HTTP MJPEG stream (http://<ESP32_IP>/stream).
  - Audio: Concurrently receives 16kHz 16-bit PCM audio via UDP (Port 5005)
           and plays it in real time through laptop speakers/headphones.
  - Face Detection: Low-latency Haar Cascade detection with 50% downscaling.
  - Crash-proof: Full guard against !buf.empty() crashes and socket timeouts.
  - Telemetry: Displays video FPS, bandwidth (KB/s), audio packet stats, and faces.
==============================================================================
"""

import sys
import time
import socket
import struct
import threading
import numpy as np
import requests
import cv2

# Try importing sounddevice for audio output
try:
    import sounddevice as sd
    AUDIO_DEVICE_AVAILABLE = True
except ImportError:
    AUDIO_DEVICE_AVAILABLE = False
    print("[Warning] 'sounddevice' library not installed. Audio playback disabled.")
    print("          Run: python -m pip install sounddevice")

# ============================================================================
# 1. USER CONFIGURATION - EDIT YOUR NETWORK AND CLIENT SETTINGS HERE
# ============================================================================
ESP32_IP = "192.168.137.42"         # XIAO ESP32S3 assigned IP address
HTTP_PORT = 80                      # HTTP MJPEG server port
UDP_AUDIO_PORT = 5005               # UDP audio port (from ESP32)
STREAM_URL = f"http://{ESP32_IP}:{HTTP_PORT}/stream"

# Feature Toggles
ENABLE_VIDEO = True                 # Display live video and face detection
ENABLE_AUDIO = True                 # Play live audio from PDM microphone
ENABLE_FACE_DETECTION = True        # Run face detection on video frames

# Tuning Parameters
AUDIO_SAMPLE_RATE = 16000           # 16000 Hz standard mono PCM
AUDIO_BLOCK_SIZE = 256              # Audio samples per block
FACE_SCALE_FACTOR = 0.5             # Downscale ratio for detector (0.5 = 2x speedup)
DETECT_EVERY_N_FRAMES = 2           # Run detector every N frames; render all frames
CONNECT_TIMEOUT_SEC = 5.0           # Socket connect timeout
READ_TIMEOUT_SEC = 10.0             # Socket frame read timeout
RECONNECT_DELAY_SEC = 2.0           # Auto-reconnect retry interval

# JPEG Markers
SOI_MARKER = b"\xff\xd8"            # Start of Image
EOI_MARKER = b"\xff\xd9"            # End of Image
MIN_JPEG_SIZE_BYTES = 128           # Minimum valid JPEG payload length

# ============================================================================
# 2. AUDIO RECEIVER THREAD (REAL-TIME UDP PCM STREAM)
# ============================================================================
class AudioStreamReceiver(threading.Thread):
    def __init__(self, port=UDP_AUDIO_PORT, sample_rate=AUDIO_SAMPLE_RATE):
        super().__init__(daemon=True)
        self.port = port
        self.sample_rate = sample_rate
        self.running = False
        self.packets_received = 0
        self.packets_lost = 0
        self.loss_percent = 0.0
        self.sock = None
        self.audio_stream = None

    def run(self):
        if not AUDIO_DEVICE_AVAILABLE or not ENABLE_AUDIO:
            return

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024 * 1024)
            self.sock.bind(("0.0.0.0", self.port))
            self.sock.settimeout(1.0)

            self.audio_stream = sd.RawOutputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="int16",
                blocksize=AUDIO_BLOCK_SIZE
            )
            self.audio_stream.start()
            self.running = True
            print(f"[Audio] Listening for 16kHz PCM audio on UDP port {self.port}...")

            expected_sequence = None

            while self.running:
                try:
                    data, _ = self.sock.recvfrom(4096)
                except socket.timeout:
                    continue
                except socket.error:
                    break

                if len(data) < 6:
                    continue

                # Header: 4-byte sequence, 2-byte sample count
                sequence, sample_count = struct.unpack("<IH", data[:6])
                audio_payload = data[6:]
                expected_bytes = sample_count * 2

                if len(audio_payload) < expected_bytes:
                    continue

                audio_payload = audio_payload[:expected_bytes]

                # Packet loss calculation
                if expected_sequence is not None and sequence > expected_sequence:
                    self.packets_lost += (sequence - expected_sequence)
                expected_sequence = sequence + 1
                self.packets_received += 1

                total = self.packets_received + self.packets_lost
                if total > 0:
                    self.loss_percent = (self.packets_lost / total) * 100.0

                # Write audio directly to speaker
                if self.audio_stream and self.audio_stream.active:
                    self.audio_stream.write(audio_payload)

        except Exception as e:
            print(f"[Audio] Exception in audio receiver: {e}")
        finally:
            self.stop()

    def stop(self):
        self.running = False
        if self.audio_stream:
            try:
                self.audio_stream.stop()
                self.audio_stream.close()
            except Exception:
                pass
            self.audio_stream = None
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
        print("[Audio] Audio receiver stopped.")


# ============================================================================
# 3. FACE DETECTOR INITIALIZATION
# ============================================================================
def load_face_detector():
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(cascade_path)
    if detector.empty():
        print(f"[Error] Failed to load Haar Cascade from: {cascade_path}")
        sys.exit(1)
    return detector


# ============================================================================
# 4. MAIN VIDEO & TELEMETRY APPLICATION
# ============================================================================
def main():
    detector = load_face_detector() if ENABLE_FACE_DETECTION else None

    print("\n" + "=" * 68)
    print(" XIAO ESP32S3 Sense - Unified Audio/Video Client & Face Detector")
    print("=" * 68)
    print(f"Target Video URL  : {STREAM_URL}")
    print(f"Target Audio Port : UDP {UDP_AUDIO_PORT} (16kHz Mono)")
    print(f"Face Detection    : {'Enabled (Haar Cascade)' if ENABLE_FACE_DETECTION else 'Disabled'}")
    print("Controls          : Press 'q', 'Q', or 'ESC' on the video window to quit")
    print("=" * 68 + "\n")

    # Start audio receiver thread
    audio_thread = AudioStreamReceiver(port=UDP_AUDIO_PORT)
    if ENABLE_AUDIO and AUDIO_DEVICE_AVAILABLE:
        audio_thread.start()

    window_name = f"XIAO ESP32S3 Sense Unified Feed ({ESP32_IP})"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)

    app_running = True

    while app_running:
        print(f"[Video] Connecting to {STREAM_URL} ...")
        response = None

        try:
            response = requests.get(
                STREAM_URL,
                stream=True,
                timeout=(CONNECT_TIMEOUT_SEC, READ_TIMEOUT_SEC)
            )

            if response.status_code != 200:
                print(f"[Video] HTTP Error {response.status_code}. Retrying in {RECONNECT_DELAY_SEC}s...")
                time.sleep(RECONNECT_DELAY_SEC)
                continue

            print("[Video] Connected! Receiving live MJPEG video stream...")

            byte_buffer = b""
            frame_counter = 0
            detected_faces = []
            fps_start_time = time.time()
            fps_display = 0.0
            bytes_received = 0
            last_rate_time = time.time()
            kb_per_sec = 0.0

            for chunk in response.iter_content(chunk_size=4096):
                if not chunk:
                    continue

                byte_buffer += chunk
                bytes_received += len(chunk)

                # Data rate calculation
                now = time.time()
                if now - last_rate_time >= 1.0:
                    kb_per_sec = (bytes_received / 1024.0) / (now - last_rate_time)
                    bytes_received = 0
                    last_rate_time = now

                # ------------------------------------------------------------
                # SAFE JPEG PARSER (Fixes !buf.empty() crashes completely)
                # ------------------------------------------------------------
                while True:
                    soi_idx = byte_buffer.find(SOI_MARKER)
                    if soi_idx == -1:
                        if len(byte_buffer) > 65536:
                            byte_buffer = byte_buffer[-4096:]
                        break

                    if soi_idx > 0:
                        byte_buffer = byte_buffer[soi_idx:]

                    eoi_idx = byte_buffer.find(EOI_MARKER)
                    if eoi_idx == -1:
                        break

                    jpg_data = byte_buffer[:eoi_idx + 2]
                    byte_buffer = byte_buffer[eoi_idx + 2:]

                    # Strict size check
                    if len(jpg_data) < MIN_JPEG_SIZE_BYTES:
                        continue

                    np_array = np.frombuffer(jpg_data, dtype=np.uint8)
                    if np_array is None or np_array.size == 0:
                        continue

                    frame = cv2.imdecode(np_array, cv2.IMREAD_COLOR)
                    if frame is None or frame.size == 0:
                        continue

                    # --------------------------------------------------------
                    # FACE DETECTION
                    # --------------------------------------------------------
                    frame_counter += 1

                    if ENABLE_FACE_DETECTION and (frame_counter % DETECT_EVERY_N_FRAMES == 0):
                        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                        if FACE_SCALE_FACTOR != 1.0:
                            small_gray = cv2.resize(
                                gray, (0, 0),
                                fx=FACE_SCALE_FACTOR, fy=FACE_SCALE_FACTOR,
                                interpolation=cv2.INTER_LINEAR
                            )
                        else:
                            small_gray = gray

                        small_gray = cv2.equalizeHist(small_gray)
                        faces_raw = detector.detectMultiScale(
                            small_gray,
                            scaleFactor=1.15,
                            minNeighbors=5,
                            minSize=(int(30 * FACE_SCALE_FACTOR), int(30 * FACE_SCALE_FACTOR))
                        )

                        scale_inv = 1.0 / FACE_SCALE_FACTOR
                        detected_faces = [
                            (int(x * scale_inv), int(y * scale_inv),
                             int(w * scale_inv), int(h * scale_inv))
                            for (x, y, w, h) in faces_raw
                        ]

                    # --------------------------------------------------------
                    # VISUAL OVERLAY & TELEMETRY
                    # --------------------------------------------------------
                    h, w = frame.shape[:2]

                    # Face bounding boxes
                    for (fx, fy, fw, fh) in detected_faces:
                        cv2.rectangle(frame, (fx, fy), (fx + fw, fy + fh), (0, 255, 0), 2)
                        cv2.putText(
                            frame, f"Face ({fw}x{fh})", (fx, max(fy - 8, 15)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1, cv2.LINE_AA
                        )

                    # Rolling FPS calculation
                    elapsed = time.time() - fps_start_time
                    if elapsed >= 1.0:
                        fps_display = frame_counter / elapsed
                        frame_counter = 0
                        fps_start_time = time.time()

                    # Telemetry box
                    cv2.putText(
                        frame, f"FPS: {fps_display:.1f} | {kb_per_sec:.1f} KB/s",
                        (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA
                    )
                    cv2.putText(
                        frame, f"Res: {w}x{h} | Faces: {len(detected_faces)}",
                        (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA
                    )

                    # Audio status indicator
                    if audio_thread.running:
                        audio_text = f"Audio: 16kHz OK ({audio_thread.packets_received} pkts, {audio_thread.loss_percent:.1f}% loss)"
                        cv2.putText(
                            frame, audio_text, (10, h - 12),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1, cv2.LINE_AA
                        )
                    else:
                        cv2.putText(
                            frame, "Audio: Inactive", (10, h - 12),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (128, 128, 128), 1, cv2.LINE_AA
                        )

                    # Display frame
                    cv2.imshow(window_name, frame)

                    # Keyboard exit
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord('q'), ord('Q'), 27):
                        print("\n[User] Exit command received.")
                        app_running = False
                        break

                if not app_running:
                    break

        except (requests.exceptions.RequestException, socket.error, TimeoutError) as e:
            print(f"[Video] Stream interrupted ({type(e).__name__}): {e}")
            print(f"[Video] Reconnecting in {RECONNECT_DELAY_SEC} seconds...")
            time.sleep(RECONNECT_DELAY_SEC)

        except Exception as e:
            print(f"[Video] Unexpected error: {e}")
            time.sleep(RECONNECT_DELAY_SEC)

        finally:
            if response is not None:
                try:
                    response.close()
                except Exception:
                    pass

    # Clean shutdown
    if audio_thread.is_alive():
        audio_thread.stop()
        audio_thread.join(timeout=2.0)

    cv2.destroyAllWindows()
    print("[Shutdown] Unified audio/video client terminated cleanly.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Shutdown] Terminated via Ctrl+C.")
        cv2.destroyAllWindows()
        sys.exit(0)
