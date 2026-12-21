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

ACTION_GROUPS = (
    "left_foot_kick", "right_foot_kick", "stand_four_legs", "sit_dowm", "go_prone",
    "stand_two_legs", "handshake", "scrape_a_bow", "nodding_motion", "boxing",
    "stretch_oneself", "pee", "press_up", "rotation_pitch", "rotation_roll",
)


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

    action_group = command.lower()
    if action_group in ACTION_GROUPS:
        mechdog.move(0, 0)
        mechdog.action_run(action_group)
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




