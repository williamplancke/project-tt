"""Run instead of robot_bridge.py, never simultaneously."""
import time
from shared.config import config
from robot.consumer import consume_commands, validate_command, command_id_from_body, finish_command

def on_command(channel, method, properties, body):
    command_id = command_id_from_body(body)
    try:
        command = validate_command(body)
        print("MockRobot received:", command.action, command.duration_s)
        if config.mock_mode == "timeout":
            channel.basic_ack(method.delivery_tag)
            print("Simulated missing status (no movement)")
            return
        if config.mock_mode == 'failed':
            status, detail = 'failed', 'Simulated actuator failure'
        elif command.stop_distance_mm is not None:
            status, detail = 'failed', 'Mock robot has no ultrasonic sensor for guarded movement'
        else:
            time.sleep(command.duration_s or 0)
            status, detail = "acknowledged", "Mock action finished (simulation only)"
    except ValueError as error:
        status, detail = "rejected", str(error)
    finish_command(channel, method.delivery_tag, command_id, status, detail)


def main():
    print("MockRobot started. Do not start robot_bridge.py simultaneously.")
    try:
        consume_commands(on_command)
    finally:
        print("MockRobot stopped.")


if __name__ == "__main__":
    main()
