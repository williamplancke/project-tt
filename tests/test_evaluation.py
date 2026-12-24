import json

import evaluation.run_eval as run_eval
import shared.models as models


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
                assert action.split(':')[0] in models.ALLOWED_ACTIONS, (case['text'], action)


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
