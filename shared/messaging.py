import threading
import contextlib
import time

import pika

from shared.config import config
import shared.models as models

COMMAND_LOCK = threading.Lock()

@contextlib.contextmanager
def open_connection():
    connection = pika.BlockingConnection(
        pika.URLParameters(config.amqp_url)
    )
    try:
        yield connection
    finally:
        if connection.is_open:
            connection.close()

def declare_queues(channel):
    channel.queue_declare(
        queue=config.command_queue, 
        durable=True,
        arguments={'x-message-ttl': 10000, 'x-max-length': 1},
    )
    
    channel.queue_declare(
        queue=config.status_queue, 
        durable=True,
        arguments={'x-message-ttl': 30000, 'x-max-length': 100},
    )

def publish_status(channel, status: models.RobotStatus):
    channel.confirm_delivery()
    channel.basic_publish(
        exchange='', 
        routing_key=config.status_queue, 
        mandatory=True,
        body=status.model_dump_json().encode('utf-8'),
        properties=pika.BasicProperties(content_type='application/json', delivery_mode=2),
    )

def send_action(action: models.RobotAction, robot_id: str) -> models.RobotStatus:
    with COMMAND_LOCK:
        with open_connection() as connection:
            # TODO
            # Raises
            # InvalidChannelNumber
            # if channel_number is neither None nor an int, or is a bool.
            # 
            # ValueError
            # if a non-zero channel_number is outside 1 to pika.channel.MAX_CHANNELS or belongs to a channel that is not closed.
            # 
            # NoFreeChannels
            # if opening it would exceed the negotiated channel_max.
            channel = connection.channel()
            declare_queues(channel)
            channel.confirm_delivery()
            
            # TODO
            # Raises ValidationError if the input data cannot be validated to form a valid model.
            command = models.RobotCommand(robot_id=robot_id, action=action)
            
            # TODO
            # Raises
            # UnroutableError
            # raised when a message published in publisher-acknowledgments mode (see BlockingChannel.confirm_delivery) is returned via Basic.Return followed by Basic.Ack.
            # 
            # NackError
            # raised when a message published in publisher-acknowledgements mode is Nack'ed by the broker. See BlockingChannel.confirm_delivery.
            channel.basic_publish(
                exchange='', 
                routing_key=config.command_queue, 
                mandatory=True,
                body=command.model_dump_json().encode('utf-8'),
                properties=pika.BasicProperties(content_type='application/json', delivery_mode=2),
            )
            
            deadline = time.monotonic() + config.status_timeout_s
                
            while time.monotonic() < deadline:
                method, _, body = channel.basic_get(queue=config.status_queue, auto_ack=False)
                
                if method is not None:
                    try:
                        status = models.RobotStatus.model_validate_json(body)
                    except ValueError:
                        channel.basic_ack(method.delivery_tag)
                        continue
                
                    channel.basic_ack(method.delivery_tag)
                
                    if status.command_id == command.command_id and status.robot_id == robot_id:
                        return status
                
                    print('Ignoring unrelated/late status:', status.command_id)
                
                connection.process_data_events(time_limit=0.1)
                
            # TODO Raises ValidationError if the input data cannot be validated to form a valid model.
            return models.RobotStatus(
                command_id=command.command_id, 
                robot_id=robot_id, 
                status=models.StatusKind.UNKNOWN,
                detail='No matching status before timeout; never retry automatically',
            )
