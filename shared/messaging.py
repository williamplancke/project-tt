from threading import Lock
import time

import pika

from shared.config import config
import shared.models as models

COMMAND_LOCK = Lock()

# TODO use a context manager and handle errors
def open_connection():
    return pika.BlockingConnection(pika.URLParameters(config.amqp_url))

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

def wait_for_status(connection, channel, command_id: str, robot_id: str, timeout_s: float) -> models.RobotStatus:
    deadline = time.monotonic() + timeout_s
    
    while time.monotonic() < deadline:
        method, _, body = channel.basic_get(queue=config.status_queue, auto_ack=False)
        
        if method is not None:
            try:
                status = models.RobotStatus.model_validate_json(body)
            except ValueError:
                channel.basic_ack(method.delivery_tag)
                continue
        
            channel.basic_ack(method.delivery_tag)
        
            if status.command_id == command_id and status.robot_id == robot_id:
                return status
        
            print('Ignoring unrelated/late status:', status.command_id)
        
        connection.process_data_events(time_limit=0.1)
        
    return models.RobotStatus(
        command_id=command_id, 
        robot_id=robot_id, 
        status='unknown',
        detail='No matching status before timeout; never retry automatically',
    )

def send_action(action: models.RobotAction, robot_id: str, timeout_seconds: float = config.status_timeout_s) -> models.RobotStatus:
    with COMMAND_LOCK:
        # TODO contextmanager
        connection = open_connection()
        
        try:
            channel = connection.channel()
            declare_queues(channel)
            channel.confirm_delivery()
            
            # Timestamp is created immediately before publish, after connection setup.
            command = models.RobotCommand(
                robot_id=robot_id, action=action.action, duration_s=action.duration_s,
            )
            
            channel.basic_publish(
                exchange='', 
                routing_key=config.command_queue, 
                mandatory=True,
                body=command.model_dump_json().encode('utf-8'),
                properties=pika.BasicProperties(content_type='application/json', delivery_mode=2),
            )
            
            return wait_for_status(
                connection, channel, command.command_id, robot_id, timeout_seconds,
            )
        finally:
            connection.close()
