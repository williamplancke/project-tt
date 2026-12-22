"""Shared consumer setup; callbacks are top-level functions, never nested."""
import json
from datetime import datetime, timezone
from shared.config import COMMAND_MAX_AGE_SECONDS, ROBOT_ID, COMMAND_QUEUE
from shared.messaging import declare_queues, open_connection, publish_status
from shared.models import RobotAction, RobotCommand, RobotStatus


def validate_command(body: bytes) -> RobotCommand:
    command = RobotCommand.model_validate_json(body)
    if command.robot_id != ROBOT_ID:
        raise ValueError("Wrong robot ID")
    if command.created_at.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")
    age = (datetime.now(timezone.utc) - command.created_at).total_seconds()
    if not -2 <= age <= COMMAND_MAX_AGE_SECONDS:
        raise ValueError("Expired or future-dated command")
    RobotAction(action=command.action, duration_s=command.duration_s)
    return command


def command_id_from_body(body: bytes) -> str:
    # Keep the correlation ID even when another command field is rejected.
    try:
        payload = json.loads(body)
    except ValueError:
        return "invalid"
    command_id = payload.get("command_id") if isinstance(payload, dict) else None
    return command_id if isinstance(command_id, str) and command_id else "invalid"


def consume_commands(on_message):
    connection = open_connection()
    try:
        channel = connection.channel()
        declare_queues(channel)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=COMMAND_QUEUE, on_message_callback=on_message, auto_ack=False)
        try:
            channel.start_consuming()
        except KeyboardInterrupt:
            # Ctrl+C is an expected shutdown, not an application error.
            print("\nStopping command consumer...")
            if channel.is_open:
                channel.stop_consuming()
    finally:
        if connection.is_open:
            connection.close()
        print("AMQP connection closed.")


def finish_command(channel, delivery_tag: int, command_id: str, status: str, detail: str):
    event = RobotStatus(command_id=command_id, robot_id=ROBOT_ID,
                        status=status, detail=detail)
    publish_status(channel, event)
    channel.basic_ack(delivery_tag)
