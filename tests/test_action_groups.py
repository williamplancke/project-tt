import runpy
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

import robot.bridge
import shared.planner
import shared.runner
from shared.config import config
from shared.models import (
    ACTION_GROUPS, MAX_MOVEMENT_DURATION_S, MIN_MOVEMENT_DURATION_S,
    RobotActionPlan, RobotCommand, RobotStatus,
)
from robot.bridge import to_udp_message
from robot.consumer import validate_command


@pytest.fixture
def execute_command(monkeypatch):
    for name in ('Hiwonder', 'network', 'HW_MechDog'):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules['HW_MechDog'].MechDog = Mock
    firmware_path = Path(__file__).resolve().parents[1] / 'esp32' / 'main.py'
    return runpy.run_path(str(firmware_path))['execute_command']


@pytest.mark.parametrize('action', ACTION_GROUPS)
def test_named_action_group_reaches_firmware(action, execute_command):
    plan = RobotActionPlan.model_validate({'actions': [{'action': action}]})
    command = RobotCommand(robot_id=config.robot_id, **plan.actions[0].model_dump())
    validated = validate_command(command.model_dump_json().encode('utf-8'))
    mechdog = Mock()

    wire_message = to_udp_message(validated)
    assert wire_message == action.upper()
    assert execute_command(wire_message, mechdog) == (None, True)
    mechdog.action_run.assert_called_once_with(action)
    mechdog.move.assert_not_called()


def test_udp_server_waits_for_action_to_start_and_finish(execute_command, monkeypatch):
    firmware = execute_command.__globals__
    clock = Mock(ticks_ms=Mock(return_value=100), ticks_diff=Mock(return_value=0))
    monkeypatch.setitem(firmware, 'time', clock)
    sock = Mock()
    sock.recvfrom.side_effect = [
        (b'PEE', ('client', 1)),
        (b'PING', ('client', 2)),
        (b'BACKWARD:1.0', ('client', 3)),
        (b'BACKWARD:1.0', ('client', 4)),
        (b'SHUTDOWN', ('client', 5)),
    ]
    monkeypatch.setitem(firmware, 'socket', Mock(socket=Mock(return_value=sock)))
    mechdog = Mock()
    mechdog.action_is_over.side_effect = [True, True, False, True, True]

    firmware['start_udp_server'](mechdog)

    assert [entry.args for entry in sock.sendto.call_args_list] == [
        (b'OK:PING', ('client', 2)),
        (b'ERROR:ACTION_BUSY', ('client', 3)),
        (b'OK:PEE', ('client', 1)),
        (b'OK:BACKWARD', ('client', 4)),
        (b'OK:SHUTDOWN', ('client', 5)),
    ]
    assert [entry.args for entry in mechdog.move.call_args_list].count((-40, 0)) == 1


def test_udp_stop_interrupts_pending_action_group(execute_command, monkeypatch):
    firmware = execute_command.__globals__
    monkeypatch.setitem(firmware, 'time', Mock(ticks_diff=Mock(return_value=0)))
    sock = Mock()
    sock.recvfrom.side_effect = [
        (b'PEE', ('client', 1)),
        (b'STOP', ('client', 2)),
        (b'SHUTDOWN', ('client', 3)),
    ]
    monkeypatch.setitem(firmware, 'socket', Mock(socket=Mock(return_value=sock)))
    mechdog = Mock()
    mechdog.action_is_over.side_effect = [True, False]

    firmware['start_udp_server'](mechdog)

    mechdog.stop_action.assert_called_once_with()
    assert [entry.args for entry in sock.sendto.call_args_list] == [
        (b'ERROR:ACTION_INTERRUPTED', ('client', 1)),
        (b'OK:STOP', ('client', 2)),
        (b'OK:SHUTDOWN', ('client', 3)),
    ]


def test_action_group_times_out_without_acknowledgment(execute_command, monkeypatch):
    firmware = execute_command.__globals__
    clock = Mock(ticks_diff=Mock(return_value=firmware['ACTION_GROUP_TIMEOUT_MS']))
    monkeypatch.setitem(firmware, 'time', clock)
    sock = Mock()
    pending = ('PEE', ('client', 1), 0, False)

    assert firmware['poll_action_group'](sock, Mock(), pending) is None
    sock.sendto.assert_called_once_with(b'ERROR:ACTION_TIMEOUT', ('client', 1))


@pytest.mark.parametrize('action', [7, '7'])
def test_plan_rejects_numeric_action_ids(action):
    with pytest.raises(ValidationError, match='action'):
        RobotActionPlan.model_validate({
            'actions': [{'action': action, 'duration_s': 0.5}],
        })


def test_firmware_rejects_numeric_action_id(execute_command):
    mechdog = Mock()
    assert execute_command('7', mechdog) == ('ERROR:INVALID_COMMAND', True)
    assert not mechdog.mock_calls


@pytest.mark.parametrize('duration_s', [MIN_MOVEMENT_DURATION_S, MAX_MOVEMENT_DURATION_S])
def test_firmware_accepts_host_movement_duration_bounds(duration_s, execute_command, monkeypatch):
    monkeypatch.setitem(execute_command.__globals__, 'time', Mock())
    plan = RobotActionPlan.model_validate({
        'actions': [{'action': 'forward', 'duration_s': duration_s}],
    })
    command = RobotCommand(robot_id=config.robot_id, **plan.actions[0].model_dump())
    assert execute_command(to_udp_message(command), Mock()) == ('OK:FORWARD', True)


@pytest.mark.parametrize(('request_text', 'action', 'turn_angle'), [
    ('Draai 0,5 seconde naar links.', 'turn_left', 20),
    ('Draai 0,5 seconde naar rechts.', 'turn_right', -20),
])
def test_turn_from_planner_output_reaches_firmware(
    request_text, action, turn_angle, execute_command, monkeypatch,
):
    response = SimpleNamespace(message=SimpleNamespace(
        content=f'{{"actions": [{{"action": "{action}", "duration_s": 0.5}}]}}',
    ))
    client = Mock()
    client.chat.return_value = response
    monkeypatch.setattr(shared.planner, 'Client', Mock(return_value=client))
    monkeypatch.setattr(shared.planner, 'OLLAMA_MODEL', 'stub')
    clock = Mock()
    monkeypatch.setitem(execute_command.__globals__, 'time', clock)

    plan = shared.planner.plan_from_text(request_text)
    command = RobotCommand(robot_id=config.robot_id, **plan.actions[0].model_dump())
    validated = validate_command(command.model_dump_json().encode('utf-8'))
    mechdog = Mock()

    wire_message = to_udp_message(validated)
    assert wire_message == f'{action.upper()}:0.5'
    assert execute_command(wire_message, mechdog) == (f'OK:{action.upper()}', True)
    assert [entry.args for entry in mechdog.move.call_args_list] == [(50, turn_angle), (0, 0)]
    clock.sleep.assert_called_once_with(0.5)


def test_guarded_forward_command_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    plan = RobotActionPlan.model_validate({
        'actions': [{'action': 'forward', 'duration_s': 1.0, 'stop_distance_mm': 200}],
    })
    command = RobotCommand(robot_id=config.robot_id, **plan.actions[0].model_dump())
    validated = validate_command(command.model_dump_json().encode('utf-8'))
    request = Mock(side_effect=['OK:DISTANCE_STOP:190', 'ERROR:DISTANCE_NOT_REACHED', 'OK:DISTANCE:420'])
    monkeypatch.setattr(robot.bridge, 'udp_request', request)

    assert robot.bridge.send_udp_command(validated) == (
        'acknowledged', 'Ultrasonic stop condition reached at 190 mm',
    )
    request.assert_called_once_with('FORWARD:1.0:200')
    assert robot.bridge.send_udp_command(validated)[0] == 'failed'
    assert robot.bridge.read_distance_mm() == 420
    request.assert_called_with('DISTANCE')


def test_distance_cli_displays_remote_sensor_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    request = Mock(return_value='ERROR:DISTANCE_UNAVAILABLE:I2C_READ_FAILED')
    monkeypatch.setattr(robot.bridge, 'udp_request', request)

    assert robot.bridge.check_distance() == 1
    assert 'replied over Wi-Fi' in capsys.readouterr().out
    request.assert_called_once_with('DISTANCE')


def test_runner_does_not_continue_if_distance_threshold_was_not_reached(monkeypatch: pytest.MonkeyPatch) -> None:
    plan = RobotActionPlan.model_validate({
        'actions': [
            {'action': 'forward', 'duration_s': 1.0, 'stop_distance_mm': 200},
            {'action': 'sit_dowm'},
        ],
    })
    status = RobotStatus(command_id='test', robot_id=config.robot_id, status='failed')
    send_action = Mock(return_value=status)
    monkeypatch.setattr(shared.runner, 'send_action', send_action)

    assert shared.runner.execute_plan(plan) == [status.model_dump(mode='json')]
    send_action.assert_called_once_with(plan.actions[0], robot_id=config.robot_id)


@pytest.mark.parametrize(
    ('action', 'duration_s', 'distance'),
    [('backward', 0.5, 200), ('forward', 1.1, 200), ('forward', 0.5, 99)],
)
def test_invalid_distance_guard_is_rejected(action: str, duration_s: float, distance: int) -> None:
    with pytest.raises(ValidationError):
        RobotCommand(robot_id=config.robot_id, action=action, duration_s=duration_s, stop_distance_mm=distance)


def test_firmware_rejects_duration_just_above_host_limit(execute_command):
    mechdog = Mock()
    wire_message = f'FORWARD:{MAX_MOVEMENT_DURATION_S + 0.01}'
    assert execute_command(wire_message, mechdog) == ('ERROR:INVALID_DURATION', True)
    assert not mechdog.mock_calls
