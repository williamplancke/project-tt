"""Translate AMQP commands into UDP for the ESP32 MechDog."""
import socket
from config import ROBOT_IP, ROBOT_UDP_PORT, UDP_TIMEOUT_SECONDS
from robot_consumer import consume_commands, validate_command, command_id_from_body, finish_command


def to_udp_message(command):
    if command.action == "stop":
        return "STOP"
    return f"{command.action.upper()}:{command.duration_s}"


def send_udp_command(command):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_socket:
        udp_socket.settimeout(UDP_TIMEOUT_SECONDS)
        udp_socket.sendto(to_udp_message(command).encode("utf-8"),
                          (ROBOT_IP, ROBOT_UDP_PORT))
        response, sender = udp_socket.recvfrom(128)
    if sender[0] != ROBOT_IP or sender[1] != ROBOT_UDP_PORT:
        return "unknown", "UDP reply from unexpected sender"
    reply = response.decode("utf-8", errors="replace").strip().upper()
    if reply.startswith("OK"):
        return "acknowledged", "ESP32 replied OK; movement not sensor-verified"
    return "unknown", "ESP32 error reply; physical outcome not proven: " + reply[:80]


def on_command(channel, method, properties, body):
    command_id = command_id_from_body(body)
    try:
        command = validate_command(body)
    except ValueError as error:
        finish_command(channel, method.delivery_tag, command_id, "rejected", str(error))
        return
    try:
        status, detail = send_udp_command(command)
    except socket.timeout:
        status, detail = "unknown", "UDP timeout: motion may have occurred; do not retry"
    except OSError as error:
        status, detail = "unknown", "UDP communication error: " + str(error)
    finish_command(channel, method.delivery_tag, command_id, status, detail)


def main():
    print(f"Bridge started: UDP {ROBOT_IP}:{ROBOT_UDP_PORT}")
    print("Do not start mock_robot.py simultaneously.")
    try:
        consume_commands(on_command)
    finally:
        print("Robot bridge stopped.")


if __name__ == "__main__":
    main()
