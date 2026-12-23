import json

from evaluation.run_eval import TESTSET, is_correct
from shared.models import ALLOWED_ACTIONS


def test_testset_is_valid():
    cases = json.loads(TESTSET.read_text(encoding="utf-8"))
    assert len(cases) >= 15
    categories = {case["category"] for case in cases}
    assert {"dubbelzinnig", "onmogelijk"} <= categories
    for case in cases:
        actions = case.get("allowed") or case["expect"]
        if actions != "reject":
            for action in actions:
                # Vangt tikfouten zoals sit_down in plaats van sit_dowm.
                assert action.split(":")[0] in ALLOWED_ACTIONS, (case["text"], action)


def test_is_correct():
    exact = {"expect": ["forward:0.5", "sit_dowm"]}
    assert is_correct(exact, ["forward:0.5", "sit_dowm"])
    assert not is_correct(exact, ["forward:1", "sit_dowm"])
    assert not is_correct(exact, "reject")

    reject = {"expect": "reject"}
    assert is_correct(reject, "reject")
    assert not is_correct(reject, ["handshake"])

    intent = {"allowed": ["handshake", "boxing"]}
    assert is_correct(intent, ["boxing", "handshake"])
    assert not is_correct(intent, ["boxing", "pee"])
    assert not is_correct(intent, "reject")
