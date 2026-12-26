import time

import pika.adapters.blocking_connection as pika_bc
import pika.spec as pika_spec
import pika

import robot.consumer as consumer
import shared.models as models
import shared.config as c

def on_command(
    channel: pika_bc.BlockingChannel, 
    method: pika_spec.Basic.Deliver, 
    properties: pika.BasicProperties, 
    body: bytes,
):
    command_id = consumer.command_id_from_body(body)
    command = consumer.validate_command(body)
    
    if isinstance(command, str):
        consumer.finish_command(
            channel, method.delivery_tag, command_id, models.StatusKind.REJECTED, command,
        )
        
        return

    print('MockRobot received:', command.action, command.duration_s)
    
    match c.config.mock_mode:
        case c.MockMode.TIMEOUT:
            channel.basic_ack(method.delivery_tag)
            print('Simulated missing status (no movement)')
            
            return
        case c.MockMode.FAILED:
            consumer.finish_command(
                channel, 
                method.delivery_tag, 
                command_id, 
                models.StatusKind.FAILED, 
                'Simulated actuator failure',
            )
        case c.MockMode.OK:
            time.sleep(command.duration_s or 0)
            
            consumer.finish_command(
                channel, 
                method.delivery_tag, 
                command_id, 
                models.StatusKind.ACKNOWLEDGED, 
                'Mock action finished (simulation only)',
            )
        case _:
            assert False

def main():
    print('MockRobot started. Do not start robot_bridge.py simultaneously.')

    try:
        consumer.consume_commands(on_command)
    except KeyboardInterrupt:
        pass

if __name__ == '__main__':
    main()
