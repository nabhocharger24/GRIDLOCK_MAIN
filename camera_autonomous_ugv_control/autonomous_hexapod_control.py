import cv2
import requests
import numpy as np
import socket
import struct
import time
import threading


# ============================================================
# CONFIGURATION
# ============================================================

# ------------------------------------------------------------
# XIAO ESP32S3 CAMERA
# ------------------------------------------------------------

CAMERA_URL = "http://192.168.137.223:80/stream"


# ------------------------------------------------------------
# HEXAPOD ESP32
#
# These values come directly from your motion controller.
# ------------------------------------------------------------

HEXAPOD_IP = "192.168.4.1"
HEXAPOD_PORT = 1234


# ------------------------------------------------------------
# PROTOCOL
# ------------------------------------------------------------

MAGIC = 0xA5


# ------------------------------------------------------------
# COMMAND IDs
# ------------------------------------------------------------

STANDBY = 0

FORWARD = 1
BACKWARD = 2

RIGHT_45 = 3
RIGHT_90 = 4
RIGHT_135 = 5

LEFT_45 = 6
LEFT_90 = 7
LEFT_135 = 8

FAST_FORWARD = 9
FAST_BACKWARD = 10

ROTATE_LEFT = 11
ROTATE_RIGHT = 12


# ============================================================
# AUTONOMOUS TRACKING SETTINGS
# ============================================================

# How often movement commands may be sent.
COMMAND_INTERVAL = 0.70


# Horizontal dead zone.
#
# If the person's face center is within this range around
# the center of the camera, the hexapod considers the person
# centered.
#
HORIZONTAL_DEAD_ZONE = 100


# ------------------------------------------------------------
# FACE SIZE
# ------------------------------------------------------------
#
# Smaller face = person is farther away.
# Larger face = person is closer.
#
# These values MUST be calibrated for your camera.
# ------------------------------------------------------------

FACE_TOO_FAR_WIDTH = 90

FACE_TOO_CLOSE_WIDTH = 190


# ------------------------------------------------------------
# TARGET LOST
# ------------------------------------------------------------

TARGET_LOST_TIMEOUT = 1.5


# ------------------------------------------------------------
# CAMERA PROCESSING
# ------------------------------------------------------------

DETECTION_SCALE = 0.5


# ============================================================
# UDP HEXAPOD CONTROLLER
# ============================================================

class HexapodController:

    def __init__(self):

        self.sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )

        self.ip = HEXAPOD_IP
        self.port = HEXAPOD_PORT

        self.sequence = 0

        self.lock = threading.Lock()

        self.last_command = None

        print(
            f"[HEXAPOD] UDP target: "
            f"{self.ip}:{self.port}"
        )


    # --------------------------------------------------------
    # SEND COMMAND
    # --------------------------------------------------------

    def send_command(self, command_id):

        if command_id < 0 or command_id > 18:
            return False


        # ----------------------------------------------------
        # Firmware protocol:
        #
        # Byte 0     = 0xA5
        # Byte 1     = command ID
        # Bytes 2-5  = uint32 sequence
        #
        # Little endian
        # ----------------------------------------------------

        with self.lock:

            packet = struct.pack(
                "<BBI",
                MAGIC,
                command_id,
                self.sequence
            )


            try:

                self.sock.sendto(
                    packet,
                    (
                        self.ip,
                        self.port
                    )
                )

                print(
                    f"[HEXAPOD] "
                    f"CMD={command_id} "
                    f"SEQ={self.sequence}"
                )

                self.sequence += 1

                self.last_command = command_id

                return True


            except Exception as e:

                print(
                    f"[UDP ERROR] {e}"
                )

                return False


    # --------------------------------------------------------
    # CLOSE
    # --------------------------------------------------------

    def close(self):

        try:
            self.sock.close()

        except:
            pass


# ============================================================
# COMMAND NAMES
# ============================================================

COMMAND_NAMES = {

    0: "STANDBY",

    1: "FORWARD",
    2: "BACKWARD",

    3: "RIGHT 45",
    4: "RIGHT 90",
    5: "RIGHT 135",

    6: "LEFT 45",
    7: "LEFT 90",
    8: "LEFT 135",

    9: "FAST FORWARD",
    10: "FAST BACKWARD",

    11: "ROTATE LEFT",
    12: "ROTATE RIGHT"
}


# ============================================================
# SEND COMMAND WITH INTERVAL CONTROL
# ============================================================

last_command_time = 0


def send_movement(controller, command_id):

    global last_command_time

    now = time.time()

    if now - last_command_time < COMMAND_INTERVAL:

        return False


    if controller.send_command(command_id):

        last_command_time = now

        return True


    return False


# ============================================================
# LOAD FACE DETECTOR
# ============================================================

cascade_path = (
    cv2.data.haarcascades
    + "haarcascade_frontalface_default.xml"
)

face_cascade = cv2.CascadeClassifier(
    cascade_path
)


# ============================================================
# OPEN CAMERA
# ============================================================

def open_camera():

    print()
    print(
        f"[VIDEO] Connecting to "
        f"{CAMERA_URL}"
    )

    try:

        stream = requests.get(
            CAMERA_URL,
            stream=True,
            timeout=10
        )

        stream.raise_for_status()

        print(
            "[VIDEO] Camera connected."
        )

        return stream


    except Exception as e:

        print(
            f"[VIDEO ERROR] {e}"
        )

        return None


# ============================================================
# MJPEG FRAME GENERATOR
# ============================================================

def mjpeg_frames(stream):

    buffer = b""

    for chunk in stream.iter_content(
        chunk_size=4096
    ):

        buffer += chunk

        start = buffer.find(
            b"\xff\xd8"
        )

        end = buffer.find(
            b"\xff\xd9",
            start + 2
        )


        if start != -1 and end != -1:

            jpg = buffer[
                start:end + 2
            ]

            buffer = buffer[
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
# MAIN AUTONOMOUS SYSTEM
# ============================================================

def main():

    global last_command_time


    print()
    print("==============================================")
    print(" AUTONOMOUS HEXAPOD HUMAN TRACKING")
    print(" XIAO ESP32S3 SENSE CAMERA")
    print(" UDP HEXAPOD CONTROLLER")
    print("==============================================")
    print()


    # --------------------------------------------------------
    # HEXAPOD CONTROLLER
    # --------------------------------------------------------

    controller = HexapodController()


    # --------------------------------------------------------
    # Put hexapod into standby first
    # --------------------------------------------------------

    print(
        "[HEXAPOD] Initial standby..."
    )

    controller.send_command(
        STANDBY
    )

    time.sleep(1)


    # --------------------------------------------------------
    # CAMERA
    # --------------------------------------------------------

    stream = open_camera()

    if stream is None:

        print(
            "[ERROR] Camera connection failed."
        )

        controller.send_command(
            STANDBY
        )

        controller.close()

        return


    # --------------------------------------------------------
    # Tracking variables
    # --------------------------------------------------------

    last_target_time = time.time()

    frame_count = 0

    current_action = "STANDBY"


    # ========================================================
    # VIDEO LOOP
    # ========================================================

    try:

        for frame in mjpeg_frames(stream):

            frame_count += 1


            # ------------------------------------------------
            # Frame dimensions
            # ------------------------------------------------

            frame_h, frame_w = frame.shape[:2]

            frame_center_x = frame_w // 2


            # ------------------------------------------------
            # Downscale for face detection
            # ------------------------------------------------

            small = cv2.resize(
                frame,
                None,
                fx=DETECTION_SCALE,
                fy=DETECTION_SCALE
            )


            gray = cv2.cvtColor(
                small,
                cv2.COLOR_BGR2GRAY
            )


            # ------------------------------------------------
            # Detect every second frame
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
            # Select largest face
            # ------------------------------------------------

            target = None


            if len(faces) > 0:

                target = max(
                    faces,
                    key=lambda f: f[2] * f[3]
                )


            # =================================================
            # TARGET FOUND
            # =================================================

            if target is not None:

                x, y, w, h = target


                # Convert coordinates back to original frame.
                x = int(
                    x / DETECTION_SCALE
                )

                y = int(
                    y / DETECTION_SCALE
                )

                w = int(
                    w / DETECTION_SCALE
                )

                h = int(
                    h / DETECTION_SCALE
                )


                target_center_x = (
                    x + w // 2
                )


                horizontal_error = (
                    target_center_x
                    - frame_center_x
                )


                last_target_time = (
                    time.time()
                )


                # ------------------------------------------------
                # Draw face box
                # ------------------------------------------------

                cv2.rectangle(
                    frame,
                    (x, y),
                    (x + w, y + h),
                    (0, 255, 0),
                    2
                )


                cv2.circle(
                    frame,
                    (
                        target_center_x,
                        y + h // 2
                    ),
                    6,
                    (0, 0, 255),
                    -1
                )


                # ------------------------------------------------
                # Camera center
                # ------------------------------------------------

                cv2.line(
                    frame,
                    (
                        frame_center_x,
                        0
                    ),
                    (
                        frame_center_x,
                        frame_h
                    ),
                    (255, 0, 0),
                    2
                )


                # =================================================
                # MOVEMENT DECISION
                # =================================================

                command = STANDBY

                action = "STANDBY"


                # ------------------------------------------------
                # PERSON IS LEFT
                # ------------------------------------------------

                if (
                    horizontal_error
                    < -HORIZONTAL_DEAD_ZONE
                ):

                    command = LEFT_90

                    action = "LEFT 90"


                # ------------------------------------------------
                # PERSON IS RIGHT
                # ------------------------------------------------

                elif (
                    horizontal_error
                    > HORIZONTAL_DEAD_ZONE
                ):

                    command = RIGHT_90

                    action = "RIGHT 90"


                # ------------------------------------------------
                # PERSON IS CENTERED
                # ------------------------------------------------

                else:

                    # --------------------------------------------
                    # Person too far
                    # --------------------------------------------

                    if (
                        w < FACE_TOO_FAR_WIDTH
                    ):

                        command = FORWARD

                        action = "FORWARD"


                    # --------------------------------------------
                    # Person too close
                    # --------------------------------------------

                    elif (
                        w > FACE_TOO_CLOSE_WIDTH
                    ):

                        command = BACKWARD

                        action = "BACKWARD"


                    # --------------------------------------------
                    # Correct distance
                    # --------------------------------------------

                    else:

                        command = STANDBY

                        action = "STANDBY"


                # ------------------------------------------------
                # Send movement command
                # ------------------------------------------------

                send_movement(
                    controller,
                    command
                )


                current_action = action


                # ------------------------------------------------
                # Display target information
                # ------------------------------------------------

                cv2.putText(
                    frame,
                    f"ACTION: {action}",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )


                cv2.putText(
                    frame,
                    f"FACE WIDTH: {w}px",
                    (20, 70),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2
                )


                cv2.putText(
                    frame,
                    f"ERROR X: {horizontal_error}px",
                    (20, 105),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2
                )


            # =================================================
            # TARGET LOST
            # =================================================

            else:

                time_since_target = (
                    time.time()
                    - last_target_time
                )


                if (
                    time_since_target
                    > TARGET_LOST_TIMEOUT
                ):

                    if send_movement(
                        controller,
                        STANDBY
                    ):

                        current_action = (
                            "TARGET LOST - STANDBY"
                        )


                cv2.putText(
                    frame,
                    "TARGET LOST",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 255),
                    2
                )


            # ------------------------------------------------
            # Display current action
            # ------------------------------------------------

            cv2.putText(
                frame,
                f"HEXAPOD: {current_action}",
                (20, frame_h - 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2
            )


            # ------------------------------------------------
            # Show camera
            # ------------------------------------------------

            cv2.imshow(
                "Autonomous Hexapod Tracking",
                frame
            )


            # ------------------------------------------------
            # Keyboard
            # ------------------------------------------------

            key = cv2.waitKey(1) & 0xFF


            if key == ord("q"):

                print()
                print(
                    "[SYSTEM] Q pressed."
                )

                break


    except KeyboardInterrupt:

        print()
        print(
            "[SYSTEM] Interrupted."
        )


    except Exception as e:

        print()
        print(
            f"[SYSTEM ERROR] {e}"
        )


    finally:

        # ----------------------------------------------------
        # SAFETY STOP
        # ----------------------------------------------------

        print()
        print(
            "[SAFETY] Sending STANDBY..."
        )


        try:

            controller.send_command(
                STANDBY
            )

            time.sleep(0.2)

        except:
            pass


        try:
            stream.close()
        except:
            pass


        controller.close()

        cv2.destroyAllWindows()


        print(
            "[SYSTEM] Shutdown complete."
        )


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    main()