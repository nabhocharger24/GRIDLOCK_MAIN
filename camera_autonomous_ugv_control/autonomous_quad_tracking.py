import cv2
import socket
import threading
import time
import requests
import numpy as np


# ============================================================
# CONFIGURATION
# ============================================================

# ------------------------------------------------------------
# XIAO ESP32-C3
# ------------------------------------------------------------

ESP32_C3_IP = "10.231.175.13"
ESP32_C3_PORT = 5000


# ------------------------------------------------------------
# XIAO ESP32S3 CAMERA
# ------------------------------------------------------------

CAMERA_URL = "http://10.231.175.64:80/stream"


# ------------------------------------------------------------
# TRACKING
# ------------------------------------------------------------

COMMAND_INTERVAL = 0.70

HEARTBEAT_INTERVAL = 0.50

RECONNECT_DELAY = 2.0

TARGET_LOST_TIMEOUT = 1.5


# ------------------------------------------------------------
# FACE SIZE
# ------------------------------------------------------------

FACE_TOO_FAR_WIDTH = 90

FACE_TOO_CLOSE_WIDTH = 180


# ------------------------------------------------------------
# HORIZONTAL DEAD ZONE
# ------------------------------------------------------------

HORIZONTAL_DEAD_ZONE = 80


# ============================================================
# GLOBAL TCP STATE
# ============================================================

sock = None

socket_lock = threading.Lock()

tcp_connected = False

program_running = True

last_command_time = 0

last_target_time = time.time()


# ============================================================
# CONNECT TO C3
# ============================================================

def connect_tcp():

    global sock
    global tcp_connected

    while program_running:

        try:

            print(
                f"[TCP] Connecting to "
                f"{ESP32_C3_IP}:{ESP32_C3_PORT}"
            )

            new_sock = socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM
            )

            new_sock.settimeout(5)

            new_sock.connect(
                (ESP32_C3_IP, ESP32_C3_PORT)
            )

            # Do not use timeout for normal operation.
            new_sock.settimeout(None)

            with socket_lock:

                sock = new_sock
                tcp_connected = True

            print("[TCP] Connected to XIAO ESP32-C3")

            return True

        except Exception as e:

            print(f"[TCP ERROR] Connection failed: {e}")

            tcp_connected = False

            time.sleep(RECONNECT_DELAY)

    return False


# ============================================================
# CLOSE TCP
# ============================================================

def close_tcp():

    global sock
    global tcp_connected

    with socket_lock:

        if sock is not None:

            try:
                sock.shutdown(socket.SHUT_RDWR)

            except:
                pass

            try:
                sock.close()

            except:
                pass

        sock = None
        tcp_connected = False


# ============================================================
# SEND RAW TCP MESSAGE
# ============================================================

def send_raw(message):

    global sock
    global tcp_connected

    data = (message + "\n").encode("utf-8")

    with socket_lock:

        if sock is None or not tcp_connected:

            return False

        try:

            sock.sendall(data)

            return True

        except Exception as e:

            print(f"[TCP ERROR] {e}")

            tcp_connected = False

            try:
                sock.close()
            except:
                pass

            sock = None

            return False


# ============================================================
# SEND MOVEMENT COMMAND
# ============================================================

def send_command(command):

    global last_command_time

    if send_raw(command):

        print(f"[QUAD] >>> {command}")

        last_command_time = time.time()

        return True

    return False


# ============================================================
# HEARTBEAT THREAD
# ============================================================

def heartbeat_loop():

    global program_running

    while program_running:

        if not tcp_connected:

            connect_tcp()

        else:

            success = send_raw("PING")

            if not success:

                print("[TCP] Heartbeat failed.")

        time.sleep(HEARTBEAT_INTERVAL)


# ============================================================
# MJPEG CAMERA STREAM
# ============================================================

def open_camera():

    print()
    print(f"[VIDEO] Connecting to {CAMERA_URL}")

    try:

        stream = requests.get(
            CAMERA_URL,
            stream=True,
            timeout=10
        )

        stream.raise_for_status()

        print("[VIDEO] Camera connected.")

        return stream

    except Exception as e:

        print(f"[VIDEO ERROR] {e}")

        return None


# ============================================================
# FACE CASCADE
# ============================================================

cascade_path = (
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

face_cascade = cv2.CascadeClassifier(cascade_path)


# ============================================================
# GET MJPEG FRAME
# ============================================================

def mjpeg_frames(stream):

    bytes_buffer = b""

    for chunk in stream.iter_content(
        chunk_size=4096
    ):

        if not program_running:
            break

        bytes_buffer += chunk

        start = bytes_buffer.find(b"\xff\xd8")

        end = bytes_buffer.find(
            b"\xff\xd9",
            start + 2
        )

        if start != -1 and end != -1:

            jpg = bytes_buffer[
                start:end + 2
            ]

            bytes_buffer = bytes_buffer[
                end + 2:
            ]

            frame = cv2.imdecode(
                np.frombuffer(
                    jpg,
                    dtype=np.uint8
                ),
                cv2.IMREAD_COLOR
            )

            if frame is not None:

                yield frame


# ============================================================
# MAIN
# ============================================================

def main():

    global program_running
    global last_target_time

    print()
    print("==============================================")
    print(" AUTONOMOUS QUADPOD HUMAN TRACKING")
    print(" XIAO ESP32S3 CAMERA")
    print(" XIAO ESP32C3 WIFI BRIDGE")
    print("==============================================")
    print()

    # --------------------------------------------------------
    # Initial TCP connection
    # --------------------------------------------------------

    if not connect_tcp():

        print("[ERROR] Could not connect to C3.")

        return


    # --------------------------------------------------------
    # Start heartbeat thread
    # --------------------------------------------------------

    heartbeat_thread = threading.Thread(
        target=heartbeat_loop,
        daemon=True
    )

    heartbeat_thread.start()


    # --------------------------------------------------------
    # Stand before tracking
    # --------------------------------------------------------

    send_command("w 0 1")


    # --------------------------------------------------------
    # Open camera
    # --------------------------------------------------------

    stream = open_camera()

    if stream is None:

        print("[ERROR] Camera unavailable.")

        send_command("w 0 1")

        program_running = False

        close_tcp()

        return


    # --------------------------------------------------------
    # Tracking state
    # --------------------------------------------------------

    frame_count = 0

    last_action = "STAND"

    last_target_time = time.time()


    # --------------------------------------------------------
    # Main video loop
    # --------------------------------------------------------

    try:

        for frame in mjpeg_frames(stream):

            if not program_running:
                break

            frame_count += 1


            # ------------------------------------------------
            # Resize for faster detection
            # ------------------------------------------------

            display_frame = frame.copy()

            small = cv2.resize(
                frame,
                None,
                fx=0.5,
                fy=0.5
            )

            gray = cv2.cvtColor(
                small,
                cv2.COLOR_BGR2GRAY
            )


            # ------------------------------------------------
            # Detect faces
            # ------------------------------------------------

            faces = []

            if frame_count % 2 == 0:

                faces = face_cascade.detectMultiScale(
                    gray,
                    scaleFactor=1.1,
                    minNeighbors=5,
                    minSize=(30, 30)
                )


            # ------------------------------------------------
            # Find largest face
            # ------------------------------------------------

            target = None

            if len(faces) > 0:

                target = max(
                    faces,
                    key=lambda f: f[2] * f[3]
                )


            # ------------------------------------------------
            # Target found
            # ------------------------------------------------

            if target is not None:

                x, y, w, h = target

                # Convert coordinates back to full frame.
                x *= 2
                y *= 2
                w *= 2
                h *= 2


                target_cx = x + w // 2

                frame_h, frame_w = (
                    display_frame.shape[:2]
                )

                frame_cx = frame_w // 2


                # Update target timer.
                last_target_time = time.time()


                # ------------------------------------------------
                # Draw target
                # ------------------------------------------------

                cv2.rectangle(
                    display_frame,
                    (x, y),
                    (x + w, y + h),
                    (0, 255, 0),
                    2
                )

                cv2.circle(
                    display_frame,
                    (target_cx, y + h // 2),
                    5,
                    (0, 0, 255),
                    -1
                )

                cv2.line(
                    display_frame,
                    (frame_cx, 0),
                    (frame_cx, frame_h),
                    (255, 0, 0),
                    2
                )


                # ------------------------------------------------
                # Horizontal position
                # ------------------------------------------------

                horizontal_error = (
                    target_cx - frame_cx
                )


                # ------------------------------------------------
                # Movement decision
                # ------------------------------------------------

                command = None
                action = "STAND"


                # Target is LEFT
                if horizontal_error < -HORIZONTAL_DEAD_ZONE:

                    command = "w 4 1"
                    action = "TURN LEFT"


                # Target is RIGHT
                elif horizontal_error > HORIZONTAL_DEAD_ZONE:

                    command = "w 3 1"
                    action = "TURN RIGHT"


                # Target is centered
                else:

                    # Too far away
                    if w < FACE_TOO_FAR_WIDTH:

                        command = "w 1 1"
                        action = "FORWARD"


                    # Too close
                    elif w > FACE_TOO_CLOSE_WIDTH:

                        command = "w 2 1"
                        action = "BACKWARD"


                    # Correct distance
                    else:

                        command = "w 0 1"
                        action = "STAND"


                # ------------------------------------------------
                # Send command at controlled interval
                # ------------------------------------------------

                now = time.time()

                if (
                    now - last_command_time
                    >= COMMAND_INTERVAL
                ):

                    if tcp_connected:

                        if send_command(command):

                            last_action = action


                # ------------------------------------------------
                # Display information
                # ------------------------------------------------

                cv2.putText(
                    display_frame,
                    f"TARGET: {action}",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )

                cv2.putText(
                    display_frame,
                    f"Face width: {w}px",
                    (20, 70),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2
                )


            # ------------------------------------------------
            # Target LOST
            # ------------------------------------------------

            else:

                time_since_target = (
                    time.time() -
                    last_target_time
                )

                if (
                    time_since_target
                    > TARGET_LOST_TIMEOUT
                ):

                    if (
                        time.time() -
                        last_command_time
                        >= COMMAND_INTERVAL
                    ):

                        if tcp_connected:

                            send_command("w 0 1")

                            last_action = "TARGET LOST"


                cv2.putText(
                    display_frame,
                    "TARGET LOST",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 255),
                    2
                )


            # ------------------------------------------------
            # TCP status
            # ------------------------------------------------

            tcp_text = (
                "TCP: CONNECTED"
                if tcp_connected
                else "TCP: RECONNECTING"
            )

            cv2.putText(
                display_frame,
                tcp_text,
                (20, frame_h - 20)
                if 'frame_h' in locals()
                else (20, 450),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2
            )


            # ------------------------------------------------
            # Show video
            # ------------------------------------------------

            cv2.imshow(
                "Autonomous Quad Tracking",
                display_frame
            )


            # ------------------------------------------------
            # Keyboard
            # ------------------------------------------------

            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):

                print()
                print("[SYSTEM] Q pressed.")

                break


    except KeyboardInterrupt:

        print()
        print("[SYSTEM] Interrupted.")


    except Exception as e:

        print()
        print(f"[SYSTEM ERROR] {e}")


    finally:

        print()
        print("[SAFETY] Sending STAND command...")

        if tcp_connected:

            send_command("w 0 1")

            # Give packet time to leave.
            time.sleep(0.2)


        program_running = False

        try:
            stream.close()
        except:
            pass

        close_tcp()

        cv2.destroyAllWindows()

        print("[SYSTEM] Shutdown complete.")


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    main()