import json
import typing

import pika.adapters.blocking_connection as pika_bc
import pydantic
import pika

import shared.messaging as messaging
from shared.config import config
import shared.models as models

def command_id_from_body(body: bytes) -> str:
    # Keep the correlation ID even when another command field is rejected.
    try:
        payload = json.loads(body)
    except ValueError:
        return 'invalid'
    command_id = payload.get('command_id') if isinstance(payload, dict) else None
    return command_id if isinstance(command_id, str) and command_id else 'invalid'


def validate_command(body: bytes) -> models.RobotCommand | str:
    try:
        return models.RobotCommand.model_validate_json(body)
    except pydantic.ValidationError as error:
        return ', '.join(str(item['loc']) + ' ' + item['msg'] for item in error.errors())

def consume_commands(
    on_message: typing.Callable[
        [pika_bc.BlockingChannel, pika.spec.Basic.Deliver, pika.BasicProperties, bytes], 
        None,
    ],
    *,
    poll: typing.Callable[[], bool] | None = None, # Poll is een extra voor de ir_sim zodat het gegevens kan verwerken
) -> None:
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
            if poll is None:
                channel.start_consuming()
            else:
                while poll():
                    connection.process_data_events(time_limit=0.05) 
        finally:    
            if channel.is_open:
                channel.stop_consuming()

def finish_command(
    channel: pika_bc.BlockingChannel, 
    delivery_tag: int, 
    command_id: str, 
    status: models.StatusKind, 
    detail: str,
    observations: models.Observations | None = None,
) -> None:
    event = models.RobotStatus(
        command_id=command_id, 
        robot_id=config.robot_id,
        status=status, 
        detail=detail,
        observations=observations,
    )
    
    if not messaging.publish_status(channel, event):
        print(f'Failed to send status {status} for command {command_id}')    
    
    channel.basic_ack(delivery_tag)
