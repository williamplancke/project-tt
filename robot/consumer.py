"""Shared consumer setup; callbacks are top-level functions, never nested."""
import collections.abc as abc
import json
from datetime import datetime, timezone

import pika.adapters.blocking_connection as pika_bc

import shared.models as models
from shared.config import config
from shared.messaging import declare_queues, open_connection, publish_status


def validate_command(body: bytes, *, allow_observe: bool = False) -> models.RobotCommand:
    command = models.RobotCommand.model_validate_json(body)
    if command.robot_id != config.robot_id:
        raise ValueError("Wrong robot ID")
    if command.created_at.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")
    age = (datetime.now(timezone.utc) - command.created_at).total_seconds()
    if not - 2 <= age <= config.command_max_age_s:
        raise ValueError("Expired or future-dated command")
    if command.action == 'observe':
        if not allow_observe:
            raise ValueError('Observation is not supported by this consumer')
        if command.duration_s is not None:
            raise ValueError('Observation cannot have a duration')

        return command

    models.RobotAction(action=command.action, duration_s=command.duration_s)

    return command


def command_id_from_body(body: bytes) -> str:
    # Keep the correlation ID even when another command field is rejected.
    try:
        payload = json.loads(body)
    except ValueError:
        return "invalid"
    command_id = payload.get("command_id") if isinstance(payload, dict) else None
    return command_id if isinstance(command_id, str) and command_id else "invalid"


def consume_commands(on_message: abc.Callable, *, poll: abc.Callable[[], bool] | None = None) -> None:
    connection = open_connection()
    try:
        channel = connection.channel()
        declare_queues(channel)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=config.command_queue, on_message_callback=on_message, auto_ack=False)
        try:
            if poll is None:
                channel.start_consuming()
            else:
                while poll():
                    connection.process_data_events(time_limit=0.05)

                if channel.is_open:
                    channel.stop_consuming()
        except KeyboardInterrupt:
            # Ctrl+C is an expected shutdown, not an application error.
            print("\nStopping command consumer...")
            if channel.is_open:
                channel.stop_consuming()
    finally:
        if connection.is_open:
            connection.close()
        print("AMQP connection closed.")


def finish_command(channel: pika_bc.BlockingChannel, delivery_tag: int, command_id: str, status: str, detail: str, observations: models.Observations | None = None) -> None:
    event = models.RobotStatus(command_id=command_id, robot_id=config.robot_id,
                               status=status, detail=detail, observations=observations)
    publish_status(channel, event)
    channel.basic_ack(delivery_tag)
