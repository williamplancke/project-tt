import Hiwonder
import network
import socket
import time
from HW_MechDog import MechDog

# Configuration
SSID = "wpl"
PASSWORD = "dontstealdata"

UDP_PORT = 5005

MAX_DURATION = 1.0

MOVEMENTS = {
    "FORWARD": (40, 0),
    "BACKWARD": (-40, 0),
    "TURN_LEFT": (50, 20),
    "TURN_RIGHT": (50, -20),
}

action_group_list = { 1:"left_foot_kick" ,  2:"right_foot_kick" ,   3:"stand_four_legs",
    4:"sit_dowm" ,        5:"go_prone" ,          6:"stand_two_legs" ,
    7:"handshake" ,       8:"scrape_a_bow" ,      9:"nodding_motion" ,
    10:"boxing" ,         11:"stretch_oneself" ,  12:"pee" ,
    13:"press_up" ,       14:"rotation_pitch" ,   15:"rotation_roll" }

def connect_wifi():
    """Connect the ESP32 to the Wi-Fi network."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    if not wlan.isconnected():
        print("Connecting to Wi-Fi...")
        wlan.connect(SSID, PASSWORD)

        for _ in range(30):
            if wlan.isconnected():
                break
            time.sleep(0.5)

    if not wlan.isconnected():
        raise RuntimeError("Wi-Fi connection failed")

    print("Connected! Robot IP:", wlan.ifconfig()[0])
    return wlan


def execute_command(command, mechdog):
    """Execute a command and return its result."""

    if command == "PING":
        return "OK:PING", True

    print("Executing:", command)

    if command == "STOP":
        mechdog.move(0, 0)
        return "OK:STOP", True

    if command == "DEFAULT":
        mechdog.move(0, 0)
        mechdog.set_default_pose()
        return "OK:DEFAULT", True

    if command == "SHUTDOWN":
        mechdog.move(0, 0)
        return "OK:SHUTDOWN", False

    if isinstance(command, int):
        action_group = action_group_list[command]
        mechdog.move(0, 0)
        mechdog.action_run(action_group)
        return f"OK:{action_group}", True
    if command.lower() in action_group_list.values():
        mechdog.move(0,0)
        mechdog.action_run(command.lower())
        return f"OK:{command}", True
    try:
        action, duration_text = command.split(":", 1)
        duration = float(duration_text)
    except (ValueError, AttributeError):
        return "ERROR:INVALID_COMMAND", True

    if action not in MOVEMENTS:
        return "ERROR:UNKNOWN_ACTION", True

    if not 0.1 <= duration <= MAX_DURATION:
        return "ERROR:INVALID_DURATION", True

    step_length, turn_angle = MOVEMENTS[action]

    try:
        mechdog.move(step_length, turn_angle)
        time.sleep(duration)
    finally:
        mechdog.move(0, 0)

    return "OK:" + action, True


def start_udp_server(mechdog):
    """Listen for UDP commands until shutdown."""

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sock.bind(("0.0.0.0", UDP_PORT))
        sock.settimeout(0.1)

        print("Listening on UDP port", UDP_PORT)

        running = True

        while running:
            try:
                data, address = sock.recvfrom(128)
            except OSError:
                continue

            command = data.decode("utf-8").strip().upper()
            print("Received:", command, "from", address)

            response, running = execute_command(command, mechdog)
            
            sock.sendto(response.encode("utf-8"), address)

    finally:
        mechdog.move(0, 0)
        sock.close()
        print("UDP server stopped")


def main():
    """Initialize the robot and manage its lifecycle."""

    mechdog = MechDog()
    wlan = None

    try:
        mechdog.set_default_pose()
        mechdog.move(0, 0)

        wlan = connect_wifi()
        start_udp_server(mechdog)

    finally:
        mechdog.move(0, 0)

        if wlan is not None:
            wlan.disconnect()
            wlan.active(False)
            print("Wi-Fi disconnected")

        print("MechDog application stopped")


if __name__ == "__main__":
    main()




