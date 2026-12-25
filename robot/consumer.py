import datetime as dt
import typing
import json

from pika.adapters.blocking_connection import BlockingChannel
import pika

import shared.messaging as messaging
from shared.config import config
import shared.models as models

# TODO we should return a ValidatedRobotCommand or check this in the constructor
def validate_command(body: bytes) -> models.RobotCommand | str:
    command = models.RobotCommand.model_validate_json(body)
    
    if command.robot_id != config.robot_id:
        return 'Wrong robot ID'
    
    if command.created_at.tzinfo is None:
        return 'Timestamp must include a timezone'
    
    age = (dt.datetime.now(dt.timezone.utc) - command.created_at).total_seconds()
    
    # TODO magic number -2
    if not -2 <= age <= config.command_max_age_s:
        return 'Expired or future-dated command'
    
    models.RobotAction(action=command.action, duration_s=command.duration_s)
    
    return command

# TODO why doesnt this come from Pydantic validation?
def command_id_from_body(body: bytes) -> str:
    try:
        payload = json.loads(body)
    except ValueError:
        return 'invalid'
    
    command_id = payload.get('command_id') if isinstance(payload, dict) else None
    
    return command_id if isinstance(command_id, str) and command_id else 'invalid'


def consume_commands(
    on_message: typing.Callable[
        [BlockingChannel, pika.spec.Basic.Deliver, pika.BasicProperties, bytes], 
        None,
    ]
):
    # TODO use a contextmanager
    connection = messaging.open_connection()
    
    try:
        channel = connection.channel()
        messaging.declare_queues(channel)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(
            queue=config.command_queue, 
            on_message_callback=on_message, 
            auto_ack=False,
        )
    
        try:
            channel.start_consuming()
        finally:    
            if channel.is_open:
                channel.stop_consuming()
    finally:
        if connection.is_open:
            connection.close()
    
        print('AMQP connection closed.')

def finish_command(channel, delivery_tag: int, command_id: str, status: str, detail: str):
    event = models.RobotStatus(
        command_id=command_id, 
        robot_id=config.robot_id,
        # TODO how can we check if it is one of the literals?
        status=status, 
        detail=detail,
    )

    messaging.publish_status(channel, event)
    channel.basic_ack(delivery_tag)
