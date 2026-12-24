"""Shared consumer setup; callbacks are top-level functions, never nested."""
import json
from typing import Callable
from datetime import datetime, timezone
from shared.config import config
from shared.messaging import declare_queues, open_connection, publish_status
from shared.models import RobotAction, RobotCommand, RobotStatus
from pika.adapters.blocking_connection import BlockingChannel
import pika

def validate_command(body: bytes) -> RobotCommand:
    command = RobotCommand.model_validate_json(body)
    if command.robot_id != config.robot_id:
        raise ValueError("Wrong robot ID")
    if command.created_at.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")
    age = (datetime.now(timezone.utc) - command.created_at).total_seconds()
    if not - 2 <= age <= config.command_max_age_s:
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


def consume_commands(on_message: Callable[[BlockingChannel, pika.spec.Basic.Deliver, pika.BasicProperties, bytes], None]):
    connection = open_connection()
    try:
        channel = connection.channel()
        declare_queues(channel)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=config.command_queue, on_message_callback=on_message, auto_ack=False)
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
    event = RobotStatus(command_id=command_id, robot_id=config.robot_id,
                        status=status, detail=detail)
    publish_status(channel, event)
    channel.basic_ack(delivery_tag)
