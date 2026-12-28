"""
Two queues, default AMQP exchange, and one synchronous command round-trip.

Teaching constraint: run one AI-app instance, with one active command at a time.
A fixed status queue is not suitable for competing independent consumers.
"""
from threading import Lock
import time
import typing

import pika

from shared.models import ActionName, RobotAction, RobotCommand, RobotStatus
from shared.config import config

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

def publish_status(channel, status: RobotStatus):
    channel.confirm_delivery()
    channel.basic_publish(
        exchange='', 
        routing_key=config.status_queue, 
        mandatory=True,
        body=status.model_dump_json().encode('utf-8'),
        properties=pika.BasicProperties(content_type='application/json', delivery_mode=2),
    )

def wait_for_status(connection, channel, command_id: str, robot_id: str, timeout_s: float) -> RobotStatus:
    deadline = time.monotonic() + timeout_s
    
    while time.monotonic() < deadline:
        method, _, body = channel.basic_get(queue=config.status_queue, auto_ack=False)
        
        if method is not None:
            try:
                status = RobotStatus.model_validate_json(body)
            except ValueError:
                channel.basic_ack(method.delivery_tag)
                continue
        
            channel.basic_ack(method.delivery_tag)
        
            if status.command_id == command_id and status.robot_id == robot_id:
                return status
        
            # A late response from an earlier command; never mistake it for this one.
            print("Ignoring unrelated/late status:", status.command_id)
        connection.process_data_events(time_limit=0.1)
    return RobotStatus(command_id=command_id, robot_id=robot_id, status="unknown",
                       detail="No matching status before timeout; never retry automatically")


def send_action(action: RobotAction, robot_id: str, timeout_seconds: float = config.status_timeout_s) -> RobotStatus:
    return send_command(action.action, robot_id, action.duration_s, timeout_seconds)


def request_observations(robot_id: str, timeout_seconds: float = config.status_timeout_s) -> RobotStatus:
    return send_command('observe', robot_id, None, timeout_seconds)


def send_command(action: typing.Literal[ActionName, 'observe'], robot_id: str, duration_s: float | None, timeout_seconds: float) -> RobotStatus:
    # The lock also protects the fixed status queue from competing calls in this process.
    with COMMAND_LOCK:
        connection = open_connection()
        try:
            channel = connection.channel()
            declare_queues(channel)
            channel.confirm_delivery()
            # Timestamp is created immediately before publish, after connection setup.
            command = RobotCommand(robot_id=robot_id, action=action, duration_s=duration_s)
            channel.basic_publish(
                exchange="", routing_key=config.command_queue, mandatory=True,
                body=command.model_dump_json().encode("utf-8"),
                properties=pika.BasicProperties(content_type="application/json", delivery_mode=2),
            )
            
            return wait_for_status(connection, channel, command.command_id,
                                   robot_id, timeout_seconds)
        finally:
            connection.close()
