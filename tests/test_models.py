import pytest
from pydantic import ValidationError
from shared.models import RobotActionPlan

@pytest.mark.parametrize('actions', [
    [{'action':'forward','duration_s':10}],
    [{'action':'forward','duration_s':1.01}],
    [{'action':'backward','duration_s':0.09}],
    [{'action':'turn','duration_s':0.5}],
    [{'action':'turn_left'}],
    [{'action':'turn_right','duration_s':1.01}],
    [{'action':'forward'}],
    [{'action':'stop','duration_s':0.5}],
    [{'action':'forward','duration_s':0.1}] * 9,
    [{'action':'forward','duration_s':2}] * 6,
    [],
])
def test_invalid(actions):
    with pytest.raises(ValidationError):
        RobotActionPlan.model_validate({'actions':actions})

def test_valid():
    plan = RobotActionPlan.model_validate({'actions':[{'action':'forward','duration_s':0.5}, {'action':'stop'}]})
    assert len(plan.actions) == 2

def test_plan_accepts_six_one_second_actions():
    plan = RobotActionPlan.model_validate({
        'actions': [{'action': 'forward', 'duration_s': 1.0}] * 6,
    })
    assert len(plan.actions) == 6


def test_plan_rejects_observation_as_movement():
    with pytest.raises(ValidationError):
        RobotActionPlan.model_validate({'actions': [{'action': 'observe'}]})
