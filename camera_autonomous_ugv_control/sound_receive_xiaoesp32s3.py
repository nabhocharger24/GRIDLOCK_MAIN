import socket
import struct
import numpy as np
import sounddevice as sd
import time


# ============================================================
# SETTINGS
# ============================================================

UDP_IP = "0.0.0.0"
UDP_PORT = 5005

SAMPLE_RATE = 16000
CHANNELS = 1

# Number of samples to buffer before playback
BUFFER_SIZE = 2048


# ============================================================
# UDP SOCKET
# ============================================================

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

sock.setsockopt(
    socket.SOL_SOCKET,
    socket.SO_RCVBUF,
    1024 * 1024
)

sock.bind((UDP_IP, UDP_PORT))

print("======================================")
print(" XIAO ESP32S3 AUDIO RECEIVER")
print("======================================")
print()
print(f"Listening on UDP port {UDP_PORT}")
print("Waiting for ESP32...")
print()


# ============================================================
# AUDIO OUTPUT
# ============================================================

audio_stream = sd.RawOutputStream(
    samplerate=SAMPLE_RATE,
    channels=CHANNELS,
    dtype="int16",
    blocksize=256,
)

audio_stream.start()


# ============================================================
# VARIABLES
# ============================================================

expected_sequence = None

packets_received = 0
packets_lost = 0

start_time = time.time()
last_status = time.time()


# ============================================================
# RECEIVE LOOP
# ============================================================

try:

    while True:

        data, address = sock.recvfrom(4096)

        # ----------------------------------------------------
        # Validate packet
        # ----------------------------------------------------

        if len(data) < 6:
            continue


        # ----------------------------------------------------
        # Read header
        # ----------------------------------------------------

        sequence, sample_count = struct.unpack(
            "<IH",
            data[:6]
        )


        # ----------------------------------------------------
        # Audio payload
        # ----------------------------------------------------

        audio_data = data[6:]

        expected_bytes = sample_count * 2

        if len(audio_data) < expected_bytes:
            continue

        audio_data = audio_data[:expected_bytes]


        # ----------------------------------------------------
        # Packet-loss detection
        # ----------------------------------------------------

        if expected_sequence is not None:

            if sequence > expected_sequence:

                lost = sequence - expected_sequence

                packets_lost += lost

        expected_sequence = sequence + 1


        packets_received += 1


        # ----------------------------------------------------
        # Send audio to laptop speaker
        # ----------------------------------------------------

        audio_stream.write(audio_data)


        # ----------------------------------------------------
        # Status display
        # ----------------------------------------------------

        if time.time() - last_status >= 2:

            elapsed = time.time() - start_time

            total_packets = packets_received + packets_lost

            if total_packets > 0:
                loss_percent = (
                    packets_lost / total_packets
                ) * 100
            else:
                loss_percent = 0


            print(
                f"\rPackets: {packets_received:,} | "
                f"Lost: {packets_lost:,} | "
                f"Loss: {loss_percent:.2f}% | "
                f"From: {address[0]}",
                end="",
                flush=True
            )

            last_status = time.time()


except KeyboardInterrupt:

    print()
    print()
    print("Stopping...")


finally:

    audio_stream.stop()
    audio_stream.close()

    sock.close()

    print("Receiver closed.")