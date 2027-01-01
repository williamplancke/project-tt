import pytest

import shared.models as models
import shared.planner as planner

@pytest.mark.parametrize('action', [*models.Action, *models.TimedAction, *models.ControlAction])
def test_prompt_mentions_every_action(action: models.Action | models.TimedAction | models.ControlAction) -> None:
    assert action.value in planner.SYSTEM_PROMPT

def test_empty_plan_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(planner, 'request_json', lambda *args, **kwargs: '{"actions": []}')

    assert isinstance(planner.plan_from_text('Vlieg naar de keuken'), str)
