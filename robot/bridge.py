import argparse
import socket

import pika.adapters.blocking_connection as pika_bc
import pika.spec as pika_spec
import pika

import robot.consumer as consumer
from shared.config import config
import shared.models as models

def to_udp_message(command: models.RobotCommand) -> str:
    match a := command.action:
        case models.SimpleRobotAction() | models.ControlRobotAction():
            return a.action.value.upper()
        case models.TimedRobotAction():
            return f'{a.action.value.upper()}:{a.duration_s}'
        
    assert False

def get_udp_request(message: str) -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_socket:
        udp_socket.settimeout(config.udp_timeout_s)
        udp_socket.connect((config.robot_ip, config.robot_udp_port))
        udp_socket.send(message.encode('utf-8'))
        
        response = udp_socket.recv(128)

    return response.decode('utf-8', errors='replace').strip().upper()

def send_udp_command(command: models.RobotCommand) -> tuple[models.StatusKind, str]:
    reply = get_udp_request(to_udp_message(command))
    
    if reply.startswith('OK'):
        return models.StatusKind.ACKNOWLEDGED, 'ESP32 replied OK; movement not sensor-verified'
    
    return models.StatusKind.UNKNOWN, 'ESP32 error reply; physical outcome not proven: ' + reply[:80]

def on_command(
    channel: pika_bc.BlockingChannel, 
    method: pika_spec.Basic.Deliver, 
    properties: pika.BasicProperties, 
    body: bytes,
):
    assert method.delivery_tag is not None
    
    command = consumer.validate_command(body)
    
    if isinstance(command, str):
        consumer.finish_command(
            channel, 
            method.delivery_tag,
            'invalid', 
            models.StatusKind.REJECTED, 
            command,
        )

        return

    if command.action == 'observe':
        consumer.finish_command(
            channel,
            method.delivery_tag,
            command.command_id,
            models.StatusKind.REJECTED,
            'Observations are only available in simulation',
        )

        return

    try:
        status, detail = send_udp_command(command)
        
        consumer.finish_command(
            channel, 
            method.delivery_tag, 
            command.command_id,
            status,
            detail,
        )
    except socket.timeout:
        consumer.finish_command(
            channel, 
            method.delivery_tag, 
            command.command_id, 
            models.StatusKind.UNKNOWN, 
            'UDP timeout: motion may have occurred; do not retry',
        )
    except OSError as error:
        consumer.finish_command(
            channel, 
            method.delivery_tag, 
            command.command_id, 
            models.StatusKind.UNKNOWN, 
            f'UDP communication error: {str(error)}',
        )

def check_connection() -> int:
    print(f'Checking UDP {config.robot_ip}:{config.robot_udp_port} with PING (no movement)')
    
    try:
        reply = get_udp_request('PING')
    except TimeoutError:
        print('No reply: check the ESP32 serial console, IP, UDP port, and network.')
        
        return 1
    except OSError as error:
        print(f'UDP error: {error}')
        
        return 1
    
    if reply != 'OK:PING':
        print(f'Received {reply!r}; check that the updated ESP32 firmware is running.')
        
        return 1
    
    print('ESP32 replied OK:PING. UDP works; motor movement was not tested.')
    
    return 0

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Test UDP without moving the robot')
    
    if parser.parse_args().check:
        raise SystemExit(check_connection())

    print(f'Bridge started: UDP {config.robot_ip}:{config.robot_udp_port}')
    print('Do not start mock_robot.py simultaneously.')
    
    consumer.consume_commands(on_command)

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
