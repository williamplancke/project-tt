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
ACTION_GROUP_TIMEOUT_MS = 10000
MIN_STOP_DISTANCE_MM = 100
MAX_STOP_DISTANCE_MM = 2000
MAX_USABLE_DISTANCE_MM = 4000
SONAR_NO_DISTANCE_CM = 6553.5
DISTANCE_SAMPLE_INTERVAL_MS = 50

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


def open_sonar() -> object:
    # Optional so a board without the sensor can still use unguarded commands.
    try:
        import Hiwonder_IIC
    except ImportError:
        print('Ultrasonic sensor driver unavailable')

        return None

    try:
        return Hiwonder_IIC.I2CSonar(Hiwonder_IIC.IIC(1))
    except OSError as error:
        print('Ultrasonic sensor setup failed:', error)

        return None


def sample_distance(sonar: object) -> 'tuple[int | None, str | None]':
    if sonar is None:
        return None, 'SENSOR_NOT_INITIALIZED'

    try:
        distance_cm = sonar.getDistance()
    except OSError as error:
        print('Ultrasonic I2C read failed:', error)

        return None, 'I2C_READ_FAILED'

    if distance_cm is None:
        return None, 'NO_READING'
    if type(distance_cm) not in (int, float):
        print('Unexpected ultrasonic reading type:', type(distance_cm))

        return None, 'INVALID_READING_TYPE'
    if distance_cm == SONAR_NO_DISTANCE_CM:
        return None, f'NO_VALID_ECHO:{distance_cm}'

    # Hiwonder's Python I2CSonar reports cm; the UDP protocol uses mm.
    distance_mm = distance_cm * 10
    if not 1 <= distance_mm <= MAX_USABLE_DISTANCE_MM:
        print('Ultrasonic reading outside usable range (cm):', distance_cm)

        return None, f'OUT_OF_RANGE:{distance_cm}'

    return int(distance_mm), None


def guarded_forward(mechdog: object, sonar: object, duration_s: float, stop_distance_mm: int) -> str:
    distance, _ = sample_distance(sonar)
    if distance is None:
        return 'ERROR:DISTANCE_UNAVAILABLE'
    if distance <= stop_distance_mm:
        return f'OK:DISTANCE_STOP:{distance}'

    duration_ms = int(duration_s * 1000)
    started_at = time.ticks_ms()
    try:
        mechdog.move(*MOVEMENTS['FORWARD'])
        remaining_ms = duration_ms - time.ticks_diff(time.ticks_ms(), started_at)
        while remaining_ms > 0:
            time.sleep_ms(min(DISTANCE_SAMPLE_INTERVAL_MS, remaining_ms))
            remaining_ms = duration_ms - time.ticks_diff(time.ticks_ms(), started_at)
            if remaining_ms <= 0:
                return 'ERROR:DISTANCE_NOT_REACHED'
            distance, _ = sample_distance(sonar)
            if distance is None:
                return 'ERROR:DISTANCE_UNAVAILABLE'
            if distance <= stop_distance_mm:
                return f'OK:DISTANCE_STOP:{distance}'
            remaining_ms = duration_ms - time.ticks_diff(time.ticks_ms(), started_at)
    finally:
        mechdog.move(0, 0)

    return 'ERROR:DISTANCE_NOT_REACHED'


def execute_command(command: str, mechdog: object, sonar: object = None) -> tuple:
    """Return (response, keep_running); None defers an action group's reply."""

    if command == 'PING':
        return 'OK:PING', True
    if command == 'DISTANCE':
        distance, error = sample_distance(sonar)

        if distance is None:
            return f'ERROR:DISTANCE_UNAVAILABLE:{error}', True

        return f'OK:DISTANCE:{distance}', True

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
        # Timed movement already stops in its finally block. A new move
        # command here can leave the controller busy when the group starts.
        if not mechdog.action_is_over():
            return "ERROR:ACTION_BUSY", True
        if mechdog.action_run(action_group) is False:
            return "ERROR:ACTION_REJECTED", True
        return None, True
    fields = command.split(':')
    if len(fields) not in (2, 3):
        return 'ERROR:INVALID_COMMAND', True
    action, duration_text = fields[:2]
    try:
        duration = float(duration_text)
        stop_distance_mm = int(fields[2]) if len(fields) == 3 else None
    except ValueError:
        return 'ERROR:INVALID_COMMAND', True

    if action not in MOVEMENTS:
        return "ERROR:UNKNOWN_ACTION", True

    if not 0.1 <= duration <= MAX_DURATION:
        return "ERROR:INVALID_DURATION", True
    if not mechdog.action_is_over():
        return "ERROR:ACTION_BUSY", True

    if stop_distance_mm is not None:
        if action != 'FORWARD' or not MIN_STOP_DISTANCE_MM <= stop_distance_mm <= MAX_STOP_DISTANCE_MM:
            return 'ERROR:INVALID_STOP_DISTANCE', True

        return guarded_forward(mechdog, sonar, duration, stop_distance_mm), True

    step_length, turn_angle = MOVEMENTS[action]

    try:
        mechdog.move(step_length, turn_angle)
        time.sleep(duration)
    finally:
        mechdog.move(0, 0)

    return "OK:" + action, True


def poll_action_group(sock, mechdog, pending):
    command, address, started_at, saw_running = pending
    if time.ticks_diff(time.ticks_ms(), started_at) >= ACTION_GROUP_TIMEOUT_MS:
        sock.sendto(b"ERROR:ACTION_TIMEOUT", address)
        return None
    if not mechdog.action_is_over():
        return command, address, started_at, True
    if saw_running:
        sock.sendto(f"OK:{command}".encode("utf-8"), address)
        return None
    # An immediate True after dispatch can mean the animation has not started yet.
    return pending


def start_udp_server(mechdog: object, sonar: object = None) -> None:
    """Listen for UDP commands until shutdown."""

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sock.bind(("0.0.0.0", UDP_PORT))
        sock.settimeout(0.02)

        print("Listening on UDP port", UDP_PORT)

        running = True
        pending = None

        while running:
            if pending is not None:
                pending = poll_action_group(sock, mechdog, pending)
            try:
                data, address = sock.recvfrom(128)
            except OSError:
                continue

            command = data.decode("utf-8").strip().upper()
            print("Received:", command, "from", address)

            if pending is not None and command not in ('PING', 'DISTANCE'):
                if command not in ("STOP", "SHUTDOWN"):
                    sock.sendto(b"ERROR:ACTION_BUSY", address)
                    continue
                mechdog.stop_action()
                sock.sendto(b"ERROR:ACTION_INTERRUPTED", pending[1])
                pending = None

            response, running = execute_command(command, mechdog, sonar)
            if response is None:
                pending = (command, address, time.ticks_ms(), False)
            else:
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
        start_udp_server(mechdog, open_sonar())

    finally:
        mechdog.move(0, 0)

        if wlan is not None:
            wlan.disconnect()
            wlan.active(False)
            print("Wi-Fi disconnected")

        print("MechDog application stopped")


if __name__ == "__main__":
    main()




