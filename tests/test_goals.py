import pydantic
import pytest

import shared.goals as goals
import shared.models as models


def test_approach_obstacle_with_follow_up() -> None:
    goal = pydantic.TypeAdapter(models.AllowedGoal).validate_python({
        'behaviour': 'approach_obstacle',
        'target_distance_mm': 200,
        'follow_up_plan': {'actions': [{'action': 'sit_dowm'}]},
    })

    assert isinstance(goal, models.Goal)
    assert goal.get_conditions() == [models.GoalCondition(observation='distance_mm', operator='<=', value=200)]
    assert goal.follow_up_plan is not None
    assert goal.follow_up_plan.actions[0].action == 'sit_dowm'


@pytest.mark.parametrize('payload', [
    {'behaviour': 'explore', 'target_distance_mm': 200},
    {'target_distance_mm': 200, 'conditions': [{'observation': 'distance_mm', 'operator': '>=', 'value': 200}]},
    {'target_distance_mm': 200, 'follow_up_plan': {'actions': [{'action': 'forward', 'duration_s': 1.1}]}},
    {'target_distance_mm': 0},
    {'target_distance_mm': -1},
    {'target_distance_mm': True},
    {'target_distance_mm': 200, 'follow_up_plan': {'actions': [{'action': 'forward'}]}},
])
def test_reject_invalid_goal(payload: dict) -> None:
    with pytest.raises(pydantic.ValidationError):
        pydantic.TypeAdapter(models.AllowedGoal).validate_python(payload)


@pytest.mark.parametrize(('distance_mm', 'expected'), [
    (201, False),
    (200, True),
    (199, True),
    (0, True),
    (None, None),
    (-1, None),
])
def test_approach_obstacle_goal(distance_mm: int | None, expected: bool | None) -> None:
    goal = models.ApproachObstacleGoal(target_distance_mm=200)
    observations = models.Observations(distance_mm=distance_mm)

    assert goals.is_goal_achieved(goal, observations) is expected


def test_goal_without_observations() -> None:
    goal = models.ApproachObstacleGoal(target_distance_mm=200)

    assert goals.is_goal_achieved(goal, None) is None


def test_distance_conditions() -> None:
    observations = models.Observations(distance_mm=250)
    minimum = models.GoalCondition(observation='distance_mm', operator='>=', value=200)
    exact = models.GoalCondition(observation='distance_mm', operator='==', value=200)

    assert goals.evaluate_condition(minimum, observations) is True
    assert goals.evaluate_condition(exact, observations) is False


def test_upright_condition() -> None:
    condition = models.GoalCondition(observation='is_upright', operator='==', value=True)

    assert goals.evaluate_condition(condition, models.Observations(is_upright=True)) is True
    assert goals.evaluate_condition(condition, models.Observations(is_upright=False)) is False
    assert goals.evaluate_condition(condition, models.Observations()) is None
