import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import robot.mock
import robot.consumer
import robot.simulations as simulations
import shared.config as settings
import shared.models as models


def test_forward_returns_updated_distance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings.config, 'mock_mode', settings.MockMode.OK)
    monkeypatch.setattr(robot.mock, 'sensor', simulations.SimulatedUltrasonicSensor(distance_mm=800))
    monkeypatch.setattr(robot.mock, 'imu', simulations.SimulatedIMU(is_upright=True))
    monkeypatch.setattr(robot.mock.time, 'sleep', Mock())
    publish_status = Mock()
    monkeypatch.setattr(robot.consumer, 'publish_status', publish_status)
    command = models.RobotCommand(robot_id=settings.config.robot_id, action='forward', duration_s=1)

    robot.mock.on_command(Mock(), Mock(delivery_tag=1), Mock(), command.model_dump_json().encode())

    publish_status.assert_called_once()
    _, status = publish_status.call_args.args
    assert status.command_id == command.command_id
    assert status.status == 'acknowledged'
    assert status.observations is not None
    assert status.observations.distance_mm == 650
    assert status.observations.is_upright is True


def test_observe_reports_fallen_robot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings.config, 'mock_mode', settings.MockMode.OK)
    monkeypatch.setattr(robot.mock, 'sensor', simulations.SimulatedUltrasonicSensor(distance_mm=800))
    monkeypatch.setattr(robot.mock, 'imu', simulations.SimulatedIMU(is_upright=False))
    publish_status = Mock()
    monkeypatch.setattr(robot.consumer, 'publish_status', publish_status)
    command = models.RobotCommand(robot_id=settings.config.robot_id, action='observe')

    robot.mock.on_command(Mock(), Mock(delivery_tag=1), Mock(), command.model_dump_json().encode())

    publish_status.assert_called_once()
    _, status = publish_status.call_args.args
    assert status.status == 'acknowledged'
    assert status.observations is not None
    assert status.observations.distance_mm == 800
    assert status.observations.is_upright is False


@pytest.mark.parametrize(
    ('action', 'duration_s', 'expected_status', 'expected_detail'),
    [
        ('pee', None, 'acknowledged', 'Mock action finished'),
        ('pee', 0.5, 'rejected', 'Action groups must not have a duration'),
        ('forward', None, 'rejected', 'Movement requires a duration'),
        ('forward', 2, 'rejected', 'duration_s'),
        ('not_an_action', 0.5, 'rejected', 'action'),
        (7, 0.5, 'rejected', 'action'),
        ('7', 0.5, 'rejected', 'action'),
    ],
)
def test_mock_reports_status_with_original_id(
    monkeypatch, action, duration_s, expected_status, expected_detail
):
    monkeypatch.setattr(robot.mock, 'MOCK_MODE', 'ok')
    monkeypatch.setattr(robot.mock.time, 'sleep', Mock())
    publish_status = Mock()
    monkeypatch.setattr(robot.consumer, 'publish_status', publish_status)
    channel = Mock()
    command = models.RobotCommand(robot_id=settings.config.robot_id, action='pee')
    # Modify the raw payload to exercise consumer-side rejection of invalid input.
    payload = command.model_dump(mode='json')
    payload.update(action=action, duration_s=duration_s)

    robot.mock.on_command(channel, SimpleNamespace(delivery_tag=1), None,
                          json.dumps(payload).encode('utf-8'))

    publish_status.assert_called_once()
    _, status = publish_status.call_args.args
    assert status.command_id == command.command_id
    assert status.status == expected_status
    assert expected_detail in status.detail
    channel.basic_ack.assert_called_once_with(1)
