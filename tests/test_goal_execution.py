import json
import unittest.mock as mock

import pytest

import cli.main as cli
import shared.messaging as messaging
import shared.models as models
import shared.planner as planner
import shared.runner as runner


INSTRUCTION = '/goal Walk towards the wall until you are 20 cm away, then sit down.'
PROPOSAL = '{"goal":{"behaviour":"approach_obstacle","target_distance_mm":200,"follow_up_plan":{"actions":[{"action":"sit_dowm"}]}}}'
STEP = '{"action":"forward","duration_s":1}'


def reading(distance_mm: int) -> models.RobotStatus:
    observations = models.Observations(distance_mm=distance_mm, is_upright=True)

    return models.RobotStatus(command_id='test', robot_id='01', status='acknowledged', observations=observations)


def test_goal_from_cli_uses_latest_feedback(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    responses = mock.Mock(side_effect=[PROPOSAL, STEP, STEP])
    send = mock.Mock(side_effect=[reading(350), reading(200), reading(200)])
    monkeypatch.setattr('builtins.input', mock.Mock(side_effect=[INSTRUCTION, 'YES', 'exit']))
    monkeypatch.setattr(planner, 'request_json', responses)
    monkeypatch.setattr(messaging, 'request_observations', mock.Mock(return_value=reading(500)))
    monkeypatch.setattr(messaging, 'send_action', send)

    cli.main()

    assert responses.call_args_list[0].args[1] == INSTRUCTION.removeprefix('/goal ')
    first = json.loads(responses.call_args_list[1].args[1])
    second = json.loads(responses.call_args_list[2].args[1])
    assert first['observations']['distance_mm'] == 500
    assert second['observations']['distance_mm'] == 350
    assert second['steps_remaining'] == first['steps_remaining'] - 1
    assert [call.args[0].action for call in send.call_args_list] == ['forward', 'forward', 'sit_dowm']
    assert 'Goal result: goal_reached' in capsys.readouterr().out


def test_goal_memory_keeps_start_and_last_three_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    short_step = '{"action":"forward","duration_s":0.5}'
    responses = mock.Mock(side_effect=[PROPOSAL, STEP, STEP, short_step, STEP, STEP, PROPOSAL, STEP])
    observe = mock.Mock(side_effect=[reading(875), reading(350)])
    send = mock.Mock(side_effect=[reading(725), reading(575), reading(500), reading(350), reading(200), reading(200), reading(200), reading(200)])
    monkeypatch.setattr('builtins.input', mock.Mock(side_effect=[INSTRUCTION, 'YES', INSTRUCTION, 'YES', 'exit']))
    monkeypatch.setattr(planner, 'request_json', responses)
    monkeypatch.setattr(messaging, 'request_observations', observe)
    monkeypatch.setattr(messaging, 'send_action', send)

    cli.main()

    first = json.loads(responses.call_args_list[1].args[1])
    fifth = json.loads(responses.call_args_list[5].args[1])
    next_goal = json.loads(responses.call_args_list[7].args[1])
    assert first['starting_observations'] == first['observations']
    assert first['recent_steps'] == []
    assert fifth['starting_observations'] == {'distance_mm': 875, 'is_upright': True}
    assert [step['observations_before']['distance_mm'] for step in fifth['recent_steps']] == [725, 575, 500]
    assert [step['action'] for step in fifth['recent_steps']] == [json.loads(STEP), json.loads(short_step), json.loads(STEP)]
    assert fifth['observations']['distance_mm'] == 350
    assert next_goal['starting_observations']['distance_mm'] == 350
    assert next_goal['recent_steps'] == []


@pytest.mark.parametrize('status', ['failed', 'unknown', 'rejected', 'acknowledged'])
def test_no_follow_up_without_valid_feedback(monkeypatch: pytest.MonkeyPatch, status: str, capsys: pytest.CaptureFixture[str]) -> None:
    result = models.RobotStatus.model_validate({'command_id': 'test', 'robot_id': '01', 'status': status})
    send = mock.Mock(return_value=result)
    monkeypatch.setattr('builtins.input', mock.Mock(side_effect=[INSTRUCTION, 'YES', 'exit']))
    monkeypatch.setattr(planner, 'request_json', mock.Mock(side_effect=[PROPOSAL, STEP]))
    monkeypatch.setattr(messaging, 'request_observations', mock.Mock(return_value=reading(350)))
    monkeypatch.setattr(messaging, 'send_action', send)

    cli.main()

    send.assert_called_once()
    assert 'Goal result: abort' in capsys.readouterr().out


def test_abort_at_step_limit(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    send = mock.Mock(return_value=reading(800))
    monkeypatch.setattr('builtins.input', mock.Mock(side_effect=[INSTRUCTION, 'YES', 'exit']))
    monkeypatch.setattr(planner, 'request_json', mock.Mock(side_effect=[PROPOSAL] + [STEP] * 7))
    monkeypatch.setattr(messaging, 'request_observations', mock.Mock(return_value=reading(800)))
    monkeypatch.setattr(messaging, 'send_action', send)

    cli.main()

    assert send.call_count == 7
    assert 'Goal result: abort' in capsys.readouterr().out


@pytest.mark.parametrize('proposal,confirmation', [
    ('{"goal":null}', []),
    ('{"goal":{"target_distance_mm":-1}}', []),
    (PROPOSAL, ['NO']),
])
def test_no_execution_without_confirmed_goal(monkeypatch: pytest.MonkeyPatch, proposal: str, confirmation: list[str]) -> None:
    observe = mock.Mock()
    monkeypatch.setattr('builtins.input', mock.Mock(side_effect=[INSTRUCTION, *confirmation, 'exit']))
    monkeypatch.setattr(planner, 'request_json', mock.Mock(return_value=proposal))
    monkeypatch.setattr(messaging, 'request_observations', observe)

    cli.main()

    observe.assert_not_called()


@pytest.mark.parametrize(('goal', 'action'), [
    (models.RetreatFromObstacleGoal(target_distance_mm=500), 'turn_left'),
    (models.FindClearPathGoal(target_distance_mm=500), 'backward'),
])
def test_forbidden_step_is_never_sent(monkeypatch: pytest.MonkeyPatch, goal: models.Goal, action: str) -> None:
    send = mock.Mock()
    response = json.dumps({'action': action, 'duration_s': 1})
    monkeypatch.setattr(planner, 'request_json', mock.Mock(return_value=response))
    monkeypatch.setattr(messaging, 'request_observations', mock.Mock(return_value=reading(350)))
    monkeypatch.setattr(messaging, 'send_action', send)

    assert runner.execute_goal(goal, mock.Mock()) == models.Decision.ABORT
    send.assert_not_called()


@pytest.mark.parametrize(('behaviour', 'step'), [
    ('retreat_from_obstacle', 'backward'),
    ('find_clear_path', 'turn_left'),
    ('find_clear_path', 'turn_right'),
])
def test_restrictions_end_before_follow_up(monkeypatch: pytest.MonkeyPatch, behaviour: str, step: str) -> None:
    proposal = PROPOSAL.replace('approach_obstacle', behaviour)
    responses = mock.Mock(side_effect=[proposal, json.dumps({'action': step, 'duration_s': 1})])
    send = mock.Mock(side_effect=[reading(200), reading(200)])
    monkeypatch.setattr(planner, 'request_json', responses)
    monkeypatch.setattr(messaging, 'request_observations', mock.Mock(return_value=reading(125)))
    monkeypatch.setattr(messaging, 'send_action', send)

    goal = planner.goal_from_text('test')
    assert goal is not None
    assert runner.execute_goal(goal, mock.Mock()) == models.Decision.GOAL_REACHED
    assert [call.args[0].action for call in send.call_args_list] == [step, 'sit_dowm']
    assert step in json.loads(responses.call_args.args[1])['allowed_actions']


def test_stop_is_always_available(monkeypatch: pytest.MonkeyPatch) -> None:
    goal = models.RetreatFromObstacleGoal(target_distance_mm=500)
    send = mock.Mock(return_value=reading(350))
    monkeypatch.setattr(planner, 'request_json', mock.Mock(return_value='{"action":"stop"}'))
    monkeypatch.setattr(messaging, 'request_observations', mock.Mock(return_value=reading(350)))
    monkeypatch.setattr(messaging, 'send_action', send)

    assert runner.execute_goal(goal, mock.Mock()) == models.Decision.ABORT
    send.assert_called_once_with(models.ControlRobotAction(action=models.ControlAction.STOP))


def test_heading_in_current_and_previous_observations(monkeypatch: pytest.MonkeyPatch) -> None:
    start = models.Observations(distance_mm=500, is_upright=True, heading_deg=0)
    current = models.Observations(distance_mm=714, is_upright=True, heading_deg=45)
    turn = models.TimedRobotAction(action=models.TimedAction.TURN_LEFT, duration_s=0.5)
    memory = models.GoalMemory(starting_observations=start)
    memory.recent_steps.append(models.PreviousStep(observations_before=start, action=turn))
    request = mock.Mock(return_value=turn.model_dump_json())
    monkeypatch.setattr(planner, 'request_json', request)

    planner.request_action(models.FindClearPathGoal(target_distance_mm=1000), current, 7, memory)

    context = json.loads(request.call_args.args[1])
    assert context['observations']['heading_deg'] == 45
    assert context['starting_observations']['heading_deg'] == 0
    assert context['recent_steps'][0]['observations_before']['heading_deg'] == 0
