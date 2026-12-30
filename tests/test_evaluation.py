import json

import pytest

import evaluation.run_eval as run_eval
import shared.models as models
import shared.planner as planner

ALLOWED_ACTIONS = {
    action.value
    for kind in (models.Action, models.TimedAction, models.ControlAction)
    for action in kind
}


def test_testset_is_valid():
    cases = json.loads(run_eval.TESTSET.read_text(encoding='utf-8'))
    assert len(cases) >= 15
    categories = {case['category'] for case in cases}
    assert {'dubbelzinnig', 'onmogelijk'} <= categories
    for case in cases:
        actions = case.get('allowed') or case['expect']
        if actions != 'reject':
            for action in actions:
                # Vangt tikfouten zoals sit_down in plaats van sit_dowm.
                assert action.split(':')[0] in ALLOWED_ACTIONS, (case['text'], action)


def test_is_correct():
    exact = {'expect': ['forward:0.5', 'sit_dowm']}
    assert run_eval.is_correct(exact, ['forward:0.5', 'sit_dowm'])
    assert not run_eval.is_correct(exact, ['forward:1', 'sit_dowm'])
    assert not run_eval.is_correct(exact, 'reject')

    reject = {'expect': 'reject'}
    assert run_eval.is_correct(reject, 'reject')
    assert not run_eval.is_correct(reject, ['handshake'])

    intent = {'allowed': ['handshake', 'boxing']}
    assert run_eval.is_correct(intent, ['boxing', 'handshake'])
    assert not run_eval.is_correct(intent, ['boxing', 'pee'])
    assert not run_eval.is_correct(intent, 'reject')


def test_ask_turns_plan_into_text(monkeypatch: pytest.MonkeyPatch) -> None:
    plan = models.RobotActionPlan.model_validate({
        'actions': [{'action': 'forward', 'duration_s': 0.5}, {'action': 'sit_dowm'}, {'action': 'stop'}],
    })
    monkeypatch.setattr(planner, 'plan_from_text', lambda text: plan)
    assert run_eval.ask('test') == ['forward:0.5', 'sit_dowm', 'stop']


def test_ask_rejects_invalid_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(planner, 'plan_from_text', lambda text: 'Field required')
    assert run_eval.ask('test') == 'reject'


@pytest.mark.parametrize('error', run_eval.OLLAMA_ERRORS)
def test_ask_stops_when_ollama_fails(monkeypatch: pytest.MonkeyPatch, error: str) -> None:
    monkeypatch.setattr(planner, 'plan_from_text', lambda text: error)

    with pytest.raises(SystemExit):
        run_eval.ask('test')
