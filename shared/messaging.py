"""Two queues, default AMQP exchange, and one synchronous command round-trip.

Teaching constraint: run one AI-app instance, with one active command at a time.
A fixed status queue is not suitable for competing independent consumers.
"""
import time
from threading import Lock
import pika
from shared.config import AMQP_URL, COMMAND_QUEUE, STATUS_QUEUE, STATUS_TIMEOUT_SECONDS
from shared.models import RobotAction, RobotCommand, RobotStatus

COMMAND_LOCK = Lock()


def open_connection():
    return pika.BlockingConnection(pika.URLParameters(AMQP_URL))


def declare_queues(channel):
    channel.queue_declare(queue=COMMAND_QUEUE, durable=True,
                          arguments={"x-message-ttl": 10000, "x-max-length": 1})
    channel.queue_declare(queue=STATUS_QUEUE, durable=True,
                          arguments={"x-message-ttl": 30000, "x-max-length": 100})


def publish_status(channel, status: RobotStatus):
    channel.confirm_delivery()
    channel.basic_publish(
        exchange="", routing_key=STATUS_QUEUE, mandatory=True,
        body=status.model_dump_json().encode("utf-8"),
        properties=pika.BasicProperties(content_type="application/json", delivery_mode=2),
    )


def wait_for_status(connection, channel, command_id: str, robot_id: str,
                    timeout_seconds: float) -> RobotStatus:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        method, _, body = channel.basic_get(queue=STATUS_QUEUE, auto_ack=False)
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


def send_action(action: RobotAction, robot_id: str, timeout_seconds: float = STATUS_TIMEOUT_SECONDS) -> RobotStatus:
    # The lock also protects the fixed status queue from competing calls in this process.
    with COMMAND_LOCK:
        connection = open_connection()
        try:
            channel = connection.channel()
            declare_queues(channel)
            channel.confirm_delivery()
            # Timestamp is created immediately before publish, after connection setup.
            command = RobotCommand(robot_id=robot_id, action=action.action,
                                   duration_s=action.duration_s)
            channel.basic_publish(
                exchange="", routing_key=COMMAND_QUEUE, mandatory=True,
                body=command.model_dump_json().encode("utf-8"),
                properties=pika.BasicProperties(content_type="application/json", delivery_mode=2),
            )
            return wait_for_status(connection, channel, command.command_id,
                                   robot_id, timeout_seconds)
        finally:
            connection.close()
