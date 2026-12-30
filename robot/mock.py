import collections.abc as abc
import functools

import pika.adapters.blocking_connection as pika_bc
import pika.spec as pika_spec
import pika

import robot.consumer as consumer
import robot.simulations as simulations
import shared.models as models
import shared.config as c

def on_command(
    channel: pika_bc.BlockingChannel, 
    method: pika_spec.Basic.Deliver, 
    properties: pika.BasicProperties, 
    body: bytes,
    *,
    simulation: simulations.Simulation,
) -> None:
    assert method.delivery_tag is not None
    
    command = consumer.validate_command(body)
    
    if isinstance(command, str):
        consumer.finish_command(
            channel, method.delivery_tag, consumer.command_id_from_body(body), models.StatusKind.REJECTED, command,
        )
        
        return

    print('MockRobot received:', command)
    
    match c.config.mock_mode:
        case c.MockMode.TIMEOUT:
            channel.basic_ack(method.delivery_tag)
            print('Simulated missing status (no movement)')
        case c.MockMode.FAILED:
            consumer.finish_command(
                channel, 
                method.delivery_tag, 
                command.command_id, 
                models.StatusKind.FAILED, 
                'Simulated sensor failure' if command.action == 'observe' else 'Simulated actuator failure',
            )
        case c.MockMode.OK:
            status = models.StatusKind.ACKNOWLEDGED
            detail = 'Mock action finished (simulation only)'
            if command.action == 'observe':
                detail = 'Observation completed'
            elif isinstance(command.action, models.TimedRobotAction):
                if not simulation.apply_movement(command.action.action.value, command.action.duration_s):
                    status = models.StatusKind.FAILED
                    detail = 'Simulated movement blocked'

            consumer.finish_command(
                channel,
                method.delivery_tag,
                command.command_id,
                status,
                detail,
                simulation.read_observations(),
            )
        case _:
            assert False

def run(simulation: simulations.Simulation, poll: abc.Callable[[], bool] | None = None) -> None:
    print(f'MockRobot started with {type(simulation).__name__}. Run only one consumer per robot.')
    try:
        consumer.consume_commands(functools.partial(on_command, simulation=simulation), poll=poll)
    except KeyboardInterrupt:
        pass
    finally:
        print('MockRobot stopped.')


def main() -> None:
    run(simulations.SimpleSimulation())


if __name__ == '__main__':
    main()
