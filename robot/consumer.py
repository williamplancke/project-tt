import typing

import pika.adapters.blocking_connection as pika_bc
import pydantic
import pika

import shared.messaging as messaging
from shared.config import config
import shared.models as models

def validate_command(body: bytes) -> models.RobotCommand | str:
    try:
        return models.RobotCommand.model_validate_json(body)
    except pydantic.ValidationError as error:
        return ', '.join(error['msg'] for error in error.errors())

def consume_commands(
    on_message: typing.Callable[
        [pika_bc.BlockingChannel, pika.spec.Basic.Deliver, pika.BasicProperties, bytes], 
        None,
    ]
):
    with messaging.open_connection() as connection:
        if connection is None:
            return
        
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

def finish_command(
    channel: pika_bc.BlockingChannel, 
    delivery_tag: int, 
    command_id: str, 
    status: models.StatusKind, 
    detail: str,
):
    event = models.RobotStatus(
        command_id=command_id, 
        robot_id=config.robot_id,
        status=status, 
        detail=detail,
    )
    
    if not messaging.publish_status(channel, event):
        print(f'Failed to send status {status} for command {command_id}')    
    
    channel.basic_ack(delivery_tag)
    