import asyncio
from bleak import BleakScanner, BleakClient


DEVICE_NAME = "HC-05"

UART_CHARACTERISTIC = "0000ffe1-0000-1000-8000-00805f9b34fb"


async def main():

    print("Searching for HC-05...")

    device = await BleakScanner.find_device_by_name(
        DEVICE_NAME,
        timeout=10
    )

    if device is None:
        print("HC-05 not found!")
        return

    print("Found HC-05")
    print("Address:", device.address)

    try:

        async with BleakClient(device) as client:

            print("Connected!")

            while True:

                command = input(
                    "\nEnter command "
                    "(or 'exit'): "
                )

                if command.lower() == "exit":
                    break

                # Add newline exactly like your Serial Terminal
                data = (command + "\n").encode("utf-8")

                print("Sending:", repr(data))

                await client.write_gatt_char(
                    UART_CHARACTERISTIC,
                    data,
                    response=True
                )

                print("Command sent!")

    except Exception as e:

        print("\nERROR:")
        print(type(e).__name__, e)


asyncio.run(main())