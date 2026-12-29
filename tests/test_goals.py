import pydantic
import pytest

import shared.models as models


def test_approach_obstacle_with_follow_up() -> None:
    goal = models.AllowedGoal.model_validate({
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
    {'target_distance_mm': 0},
    {'target_distance_mm': -1},
    {'target_distance_mm': True},
    {'target_distance_mm': 200, 'follow_up_plan': {'actions': [{'action': 'forward'}]}},
])
def test_reject_invalid_goal(payload: dict) -> None:
    with pytest.raises(pydantic.ValidationError):
        models.AllowedGoal.model_validate(payload)
