import pytest
from pydantic import ValidationError
from models import ProposedPlan, RobotActionPlan

@pytest.mark.parametrize('actions', [
    [{'action':'forward','duration_s':10}],
    [{'action':'turn','duration_s':0.5}],
    [{'action':'forward'}],
    [{'action':'stop','duration_s':0.5}],
    [{'action':'forward','duration_s':1}, {'action':'backward','duration_s':1}, {'action':'forward','duration_s':0.1}],
    [{'action':'forward','duration_s':0.1}] * 4,
    [],
])
def test_invalid(actions):
    with pytest.raises(ValidationError):
        RobotActionPlan.model_validate({'actions':actions})

def test_valid():
    plan = RobotActionPlan.model_validate({'actions':[{'action':'forward','duration_s':0.5}, {'action':'stop'}]})
    assert len(plan.actions) == 2

def test_proposal_preserves_unsafe_value():
    proposed = ProposedPlan.model_validate({'actions':[{'action':'forward','duration_s':10}]})
    assert proposed.actions[0].duration_s == 10
    with pytest.raises(ValidationError):
        RobotActionPlan.model_validate(proposed.model_dump())
