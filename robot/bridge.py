"""Translate AMQP commands into UDP for the ESP32 MechDog."""
import argparse
import socket
from shared.config import config
from shared.models import ACTION_GROUPS
from robot.consumer import consume_commands, validate_command, command_id_from_body, finish_command

def to_udp_message(command):
    if command.action == "stop" or command.action in ACTION_GROUPS:
        return command.action.upper()
    return f"{command.action.upper()}:{command.duration_s}"

def udp_request(message):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_socket:
        udp_socket.settimeout(config.udp_timeout_s)
        udp_socket.connect((config.robot_ip, config.robot_udp_port))
        udp_socket.send(message.encode("utf-8"))
        response = udp_socket.recv(128)
    return response.decode("utf-8", errors="replace").strip().upper()


def send_udp_command(command):
    reply = udp_request(to_udp_message(command))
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


def check_connection():
    target = f"{config.robot_ip}:{config.robot_udp_port}"
    print(f"Checking UDP {target} with PING (no movement)")
    try:
        reply = udp_request("PING")
    except TimeoutError:
        print("No reply: check the ESP32 serial console, IP, UDP port, and network.")
        return 1
    except OSError as error:
        print(f"UDP error: {error}")
        return 1
    if reply != "OK:PING":
        print(f"Received {reply!r}; check that the updated ESP32 firmware is running.")
        return 1
    print("ESP32 replied OK:PING. UDP works; motor movement was not tested.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Test UDP without moving the robot")
    if parser.parse_args().check:
        return check_connection()

    print(f"Bridge started: UDP {config.robot_ip}:{config.robot_udp_port}")
    print("Do not start mock_robot.py simultaneously.")
    try:
        consume_commands(on_command)
    finally:
        print("Robot bridge stopped.")


if __name__ == "__main__":
    raise SystemExit(main())
