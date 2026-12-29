"""Run instead of robot_bridge.py, never simultaneously."""
import time

import pika
import pika.adapters.blocking_connection as pika_bc
import pika.spec as pika_spec

import robot.consumer as consumer
import robot.simulations as simulations
import shared.config as settings
import shared.models as models

sensor = simulations.SimulatedUltrasonicSensor()
imu = simulations.SimulatedIMU()


def read_observations() -> models.Observations:
    return models.Observations(distance_mm=sensor.read_distance_mm(), is_upright=imu.read_is_upright())


def on_command(channel: pika_bc.BlockingChannel, method: pika_spec.Basic.Deliver, properties: pika.BasicProperties, body: bytes) -> None:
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
        observations = read_observations()
        consumer.finish_command(channel, method.delivery_tag, command_id, 'acknowledged', 'Observation completed', observations)
        return

    time.sleep(command.duration_s or 0)
    if command.duration_s is not None:
        sensor.apply_movement(command.action, command.duration_s)

    observations = read_observations()
    consumer.finish_command(channel, method.delivery_tag, command_id, 'acknowledged', 'Mock action finished (simulation only)', observations)


def main() -> None:
    print("MockRobot started. Do not start robot_bridge.py simultaneously.")
    try:
        consumer.consume_commands(on_command)
    finally:
        print("MockRobot stopped.")


if __name__ == "__main__":
    main()
