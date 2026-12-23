import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import robot.mock
import robot.consumer
from shared.config import config
from shared.models import RobotCommand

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
    command = RobotCommand(robot_id=config.robot_id, action='pee')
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
