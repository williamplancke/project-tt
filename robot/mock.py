"""Run instead of robot_bridge.py, never simultaneously."""
import collections.abc as abc
import functools

import pika
import pika.adapters.blocking_connection as pika_bc
import pika.spec as pika_spec

import robot.consumer as consumer
import robot.simulations as simulations
import shared.config as settings
import shared.models as models


def on_command(channel: pika_bc.BlockingChannel, method: pika_spec.Basic.Deliver, properties: pika.BasicProperties, body: bytes, *, simulation: simulations.Simulation) -> None:
    command_id = consumer.command_id_from_body(body)
    try:
        command = consumer.validate_command(body, allow_observe=True)
    except ValueError as error:
        consumer.finish_command(channel, method.delivery_tag, command_id, 'rejected', str(error))
        return

    print(f'MockRobot received: {command.action} {command.duration_s}')
    match settings.config.mock_mode:
        case settings.MockMode.TIMEOUT:
            channel.basic_ack(method.delivery_tag)
            print('Simulated missing status (no movement)')
            return
        case settings.MockMode.FAILED:
            detail = 'Simulated sensor failure' if command.action == 'observe' else 'Simulated actuator failure'
            consumer.finish_command(channel, method.delivery_tag, command_id, 'failed', detail)
            return
        case settings.MockMode.OK:
            pass
        case _:
            assert False

    if command.action == 'observe':
        observations = simulation.read_observations()
        consumer.finish_command(channel, method.delivery_tag, command_id, 'acknowledged', 'Observation completed', observations)
        return

    if command.duration_s is not None:
        if not simulation.apply_movement(command.action, command.duration_s):
            consumer.finish_command(channel, method.delivery_tag, command_id, 'failed', 'Simulated movement blocked', simulation.read_observations())
            return

    observations = simulation.read_observations()
    consumer.finish_command(channel, method.delivery_tag, command_id, 'acknowledged', 'Mock action finished (simulation only)', observations)


def run(simulation: simulations.Simulation, poll: abc.Callable[[], bool] | None = None) -> None:
    print(f'MockRobot started with {type(simulation).__name__}. Run only one consumer per robot.')
    try:
        consumer.consume_commands(functools.partial(on_command, simulation=simulation), poll=poll)
    finally:
        print('MockRobot stopped.')


def main() -> None:
    run(simulations.SimpleSimulation())


if __name__ == '__main__':
    main()
