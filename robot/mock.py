"""Run instead of robot_bridge.py, never simultaneously."""
import time
from shared.config import MOCK_MODE
from robot.consumer import consume_commands, validate_command, command_id_from_body, finish_command


def on_command(channel, method, properties, body):
    command_id = command_id_from_body(body)
    try:
        command = validate_command(body)
        print("MockRobot received:", command.action, command.duration_s)
        if MOCK_MODE == "timeout":
            channel.basic_ack(method.delivery_tag)
            print("Simulated missing status (no movement)")
            return
        if MOCK_MODE == "failed":
            status, detail = "failed", "Simulated actuator failure"
        else:
            time.sleep(command.duration_s or 0)
            status, detail = "acknowledged", "Mock action finished (simulation only)"
    except ValueError as error:
        status, detail = "rejected", str(error)
    finish_command(channel, method.delivery_tag, command_id, status, detail)


def main():
    if MOCK_MODE not in {"ok", "failed", "timeout"}:
        raise ValueError("MOCK_MODE must be ok, failed, or timeout")
    print("MockRobot started. Do not start robot_bridge.py simultaneously.")
    try:
        consume_commands(on_command)
    finally:
        print("MockRobot stopped.")


if __name__ == "__main__":
    main()
