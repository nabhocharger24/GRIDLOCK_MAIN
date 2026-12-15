import socket
import threading
import time


# ============================================================
# CONFIGURATION
# ============================================================

ESP32_C3_IP = "10.231.175.13"
ESP32_C3_PORT = 5000

RECONNECT_DELAY = 2.0
HEARTBEAT_INTERVAL = 0.5


# ============================================================
# GLOBAL TCP STATE
# ============================================================

sock = None
socket_lock = threading.Lock()

tcp_connected = False
program_running = True


# ============================================================
# CONNECT TO ESP32-C3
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

            # Normal operation = blocking socket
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
# SEND RAW COMMAND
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
# SEND ROBOT COMMAND
# ============================================================

def send_command(command):

    if send_raw(command):

        print(f"[ROBOT] >>> {command}")

        return True

    print("[ROBOT] Command failed - TCP disconnected.")

    return False


# ============================================================
# HEARTBEAT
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
# HELP
# ============================================================

def print_help():

    print()
    print("================================================")
    print("           QUADPOD MANUAL CONTROL")
    print("================================================")
    print()
    print("Movement commands:")
    print()
    print("  0  / stand       -> w 0 1")
    print("  1  / forward     -> w 1 1")
    print("  2  / backward    -> w 2 1")
    print("  3  / right       -> w 3 1")
    print("  4  / left        -> w 4 1")
    print()
    print("Direct commands:")
    print()
    print("  w 0 1")
    print("  w 1 1")
    print("  w 2 1")
    print("  w 3 1")
    print("  w 4 1")
    print()
    print("Other commands:")
    print()
    print("  ping       -> send PING")
    print("  status     -> TCP connection status")
    print("  help       -> show this menu")
    print("  q          -> stop robot and exit")
    print()
    print("================================================")
    print()


# ============================================================
# COMMAND PROCESSOR
# ============================================================

def process_command(user_input):

    command = user_input.strip().lower()

    if not command:
        return True

    # --------------------------------------------------------
    # EXIT
    # --------------------------------------------------------

    if command in ["q", "quit", "exit"]:

        send_command("w 0 1")

        return False

    # --------------------------------------------------------
    # HELP
    # --------------------------------------------------------

    if command in ["help", "h", "?"]:

        print_help()

        return True

    # --------------------------------------------------------
    # STATUS
    # --------------------------------------------------------

    if command == "status":

        if tcp_connected:

            print("[STATUS] TCP CONNECTED")

        else:

            print("[STATUS] TCP DISCONNECTED")

        return True

    # --------------------------------------------------------
    # PING
    # --------------------------------------------------------

    if command == "ping":

        send_command("PING")

        return True

    # --------------------------------------------------------
    # SIMPLE MOVEMENT COMMANDS
    # --------------------------------------------------------

    commands = {

        "0": "w 0 1",
        "stand": "w 0 1",

        "1": "w 1 1",
        "forward": "w 1 1",
        "f": "w 1 1",

        "2": "w 2 1",
        "backward": "w 2 1",
        "back": "w 2 1",
        "b": "w 2 1",

        "3": "w 3 1",
        "right": "w 3 1",
        "r": "w 3 1",

        "4": "w 4 1",
        "left": "w 4 1",
        "l": "w 4 1",
    }

    if command in commands:

        send_command(commands[command])

        return True

    # --------------------------------------------------------
    # DIRECT W COMMAND
    # --------------------------------------------------------

    parts = command.split()

    if len(parts) == 3 and parts[0] == "w":

        try:

            movement = int(parts[1])
            value = int(parts[2])

            if movement in [0, 1, 2, 3, 4]:

                send_command(
                    f"w {movement} {value}"
                )

                return True

        except ValueError:

            pass

    # --------------------------------------------------------
    # UNKNOWN COMMAND
    # --------------------------------------------------------

    print(
        f"[ERROR] Unknown command: {user_input}"
    )

    print(
        "Type 'help' to see available commands."
    )

    return True


# ============================================================
# MAIN
# ============================================================

def main():

    global program_running

    print()
    print("==============================================")
    print("        MANUAL QUADPOD TERMINAL")
    print("        XIAO ESP32-C3 WIFI CONTROL")
    print("==============================================")
    print()

    # --------------------------------------------------------
    # Initial connection
    # --------------------------------------------------------

    if not connect_tcp():

        print("[ERROR] Could not connect to ESP32-C3.")

        return

    # --------------------------------------------------------
    # Start heartbeat
    # --------------------------------------------------------

    heartbeat_thread = threading.Thread(
        target=heartbeat_loop,
        daemon=True
    )

    heartbeat_thread.start()

    # --------------------------------------------------------
    # SAFETY: STAND ON STARTUP
    # --------------------------------------------------------

    send_command("w 0 1")

    print_help()

    # --------------------------------------------------------
    # TERMINAL LOOP
    # --------------------------------------------------------

    try:

        while program_running:

            try:

                user_input = input("QUADPOD >>> ")

            except EOFError:

                break

            if not process_command(user_input):

                break

    except KeyboardInterrupt:

        print()
        print("[SYSTEM] Ctrl+C pressed.")

    finally:

        # ----------------------------------------------------
        # SAFETY STOP
        # ----------------------------------------------------

        print()
        print("[SAFETY] Sending STAND command...")

        if tcp_connected:

            send_command("w 0 1")

            # Give packet time to leave
            time.sleep(0.2)

        program_running = False

        close_tcp()

        print("[SYSTEM] Shutdown complete.")


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    main()