import json
import unittest.mock as mock

import pytest

import shared.behaviours as behaviours
import shared.models as models


@pytest.mark.parametrize('action_name', ['turn_left', 'forward'])
def test_model_chooses_action_and_duration(action_name: str) -> None:
    goal = models.ApproachObstacleGoal(target_distance_mm=200)
    observations = models.Observations(distance_mm=800, is_upright=True)
    proposal = {'action': action_name, 'duration_s': 0.4}

    with mock.patch('shared.planner.ollama.Client') as client:
        chat = client.return_value.__enter__.return_value.chat
        chat.return_value.message.content = json.dumps(proposal)
        decision = behaviours.decide_next_action(goal, observations)

    chat.assert_called_once()
    context = json.loads(chat.call_args.kwargs['messages'][1]['content'])
    assert context['goal'] == {'behaviour': 'approach_obstacle', 'target_distance_mm': 200}
    assert context['observations'] == {'distance_mm': 800, 'is_upright': True}
    assert isinstance(decision, models.RobotAction)
    assert decision.model_dump() == proposal


@pytest.mark.parametrize(('distance_mm', 'is_upright', 'expected'), [
    (200, True, models.Decision.GOAL_REACHED),
    (150, True, models.Decision.GOAL_REACHED),
    (800, False, models.Decision.ABORT),
    (200, False, models.Decision.ABORT),
    (800, None, models.Decision.ABORT),
    (None, True, models.Decision.ABORT),
    (-1, True, models.Decision.ABORT),
])
def test_skip_model_when_finished_or_unsafe(distance_mm: int | None, is_upright: bool | None, expected: models.Decision) -> None:
    goal = models.ApproachObstacleGoal(target_distance_mm=200)
    observations = models.Observations(distance_mm=distance_mm, is_upright=is_upright)

    with mock.patch('shared.planner.ollama.Client') as client:
        assert behaviours.decide_next_action(goal, observations) is expected

    client.assert_not_called()


def test_abort_without_observations() -> None:
    goal = models.ApproachObstacleGoal(target_distance_mm=200)

    assert behaviours.decide_next_action(goal, None) is models.Decision.ABORT


@pytest.mark.parametrize('response', [
    'invalid JSON',
    '{"action":"fly"}',
    '{"action":"forward"}',
    '{"action":"forward","duration_s":1.1}',
    '{"action":"stop","extra":true}',
    '{"actions":[{"action":"stop"}]}',
])
def test_abort_invalid_proposal(response: str) -> None:
    goal = models.ApproachObstacleGoal(target_distance_mm=200)
    observations = models.Observations(distance_mm=800, is_upright=True)

    with mock.patch('shared.planner.ollama.Client') as client:
        chat = client.return_value.__enter__.return_value.chat
        chat.return_value.message.content = response
        assert behaviours.decide_next_action(goal, observations) is models.Decision.ABORT


def test_abort_when_model_unavailable() -> None:
    goal = models.ApproachObstacleGoal(target_distance_mm=200)
    observations = models.Observations(distance_mm=800, is_upright=True)

    with mock.patch('shared.planner.ollama.Client') as client:
        chat = client.return_value.__enter__.return_value.chat
        chat.side_effect = ConnectionError
        assert behaviours.decide_next_action(goal, observations) is models.Decision.ABORT
