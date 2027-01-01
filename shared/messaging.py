import typing
import threading
import contextlib
import time

import pika.adapters.blocking_connection as pika_bc
import pika.exceptions
import pika

from shared.config import config
import shared.emergency as emergency
import shared.models as models

COMMAND_LOCK = threading.Lock()

@contextlib.contextmanager
def open_connection():
    try:
        connection = pika.BlockingConnection(pika.URLParameters(config.amqp_url))
    except pika.exceptions.AMQPConnectionError:
        print(f'Cannot connect to AMQP. Check if an instance is running at {config.amqp_url}')
        
        yield None
        
        return
    
    try:
        yield connection
    finally:
        if connection.is_open:
            connection.close()

def declare_queues(channel: pika_bc.BlockingChannel):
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

def publish_status(channel: pika_bc.BlockingChannel, status: models.RobotStatus) -> bool:
    channel.confirm_delivery()
    
    try:
        channel.basic_publish(
            exchange='', 
            routing_key=config.status_queue, 
            mandatory=True,
            body=status.model_dump_json().encode('utf-8'),
            properties=pika.BasicProperties(content_type='application/json', delivery_mode=2),
        )
    except (pika.exceptions.UnroutableError, pika.exceptions.NackError):
        return False

    return True

def request_observations() -> models.RobotStatus:
    return send_action('observe')

def send_action(action: models.RobotAction | typing.Literal['observe']) -> models.RobotStatus:
    with COMMAND_LOCK:
        with open_connection() as connection:
            command = models.RobotCommand(robot_id=config.robot_id, action=action)
            
            if connection is None:
                return models.RobotStatus(
                    command_id=command.command_id, 
                    robot_id=config.robot_id, 
                    status=models.StatusKind.UNKNOWN,
                    detail=f'RabbitMQ communication error',
                )
            
            channel = connection.channel()
            declare_queues(channel)
            channel.confirm_delivery()

            if emergency.STOP_REQUESTED.is_set():
                return models.RobotStatus(
                    command_id=command.command_id,
                    robot_id=config.robot_id,
                    status=models.StatusKind.REJECTED,
                    detail='Emergency stop requested',
                )
            
            try:
                channel.basic_publish(
                    exchange='', 
                    routing_key=config.command_queue, 
                    mandatory=True,
                    body=command.model_dump_json().encode('utf-8'),
                    properties=pika.BasicProperties(content_type='application/json', delivery_mode=2),
                )
            except (pika.exceptions.UnroutableError, pika.exceptions.NackError) as error:
                return models.RobotStatus(
                    command_id=command.command_id, 
                    robot_id=config.robot_id, 
                    status=models.StatusKind.UNKNOWN,
                    detail=f'RabbitMQ communication error: {error}',
                )
            
            deadline = time.monotonic() + config.status_timeout_s
                
            while time.monotonic() < deadline:
                method, _, body = channel.basic_get(queue=config.status_queue, auto_ack=False)
                
                if method is not None and body is not None and method.delivery_tag is not None:
                    try:
                        status = models.RobotStatus.model_validate_json(body)
                    except ValueError:
                        channel.basic_ack(method.delivery_tag)
                        continue
                
                    channel.basic_ack(method.delivery_tag)
                
                    if status.command_id == command.command_id and status.robot_id == config.robot_id:
                        return status
                
                    print('Ignoring unrelated/late status:', status.command_id)
                
                connection.process_data_events(time_limit=0.1)
                
            return models.RobotStatus(
                command_id=command.command_id, 
                robot_id=config.robot_id, 
                status=models.StatusKind.UNKNOWN,
                detail='No matching status before timeout; never retry automatically',
            )
