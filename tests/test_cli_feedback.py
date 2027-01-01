import unittest.mock as mock

import pytest

import cli.main as cli
import shared.messaging as messaging
import shared.models as models


def test_cli_shows_distance_per_action(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    plan = models.RobotActionPlan(actions=[
        models.TimedRobotAction(action=models.TimedAction.FORWARD, duration_s=1),
        models.ControlRobotAction(action=models.ControlAction.STOP),
    ])
    statuses = [
        models.RobotStatus(command_id='1', robot_id='01', status='acknowledged', observations=models.Observations(distance_mm=650, heading_deg=0)),
        models.RobotStatus(command_id='2', robot_id='01', status='unknown', detail='Timeout'),
    ]
    monkeypatch.setattr('builtins.input', mock.Mock(side_effect=['Walk and stop', 'YES', 'exit']))
    monkeypatch.setattr(cli.planner, 'plan_from_text', mock.Mock(return_value=plan))
    monkeypatch.setattr(messaging, 'send_action', mock.Mock(side_effect=statuses))

    cli.main()

    output = capsys.readouterr().out
    assert 'forward | acknowledged | Distance (mm): 650' in output
    assert 'stop | unknown | Distance (mm): None' in output
    assert 'Timeout' in output
    assert output.count('Heading:') == 1
    assert 'Heading: 0°' in output
