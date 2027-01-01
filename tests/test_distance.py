import pytest

import shared.distance as distance
import shared.models as models

@pytest.fixture(autouse=True)
def fixed_speed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(distance, 'SPEED_M_PER_S', {'forward': 0.15, 'backward': 0.1})

@pytest.mark.parametrize('direction, distance_m, durations', [
    ('forward', 0.15, [1.0]),
    ('backward', 0.15, [0.75, 0.75]),
    ('forward', 0.3, [1.0, 1.0]),
    ('forward', 0.31, [0.69, 0.69, 0.69]),
    ('forward', 0.6, [1.0] * 4),
    ('forward', 1.2, [1.0] * 8),
])
def test_distance_becomes_valid_plan(direction: str, distance_m: float, durations: list[float]) -> None:
    actions = distance.distance_to_actions(direction, distance_m)

    assert actions is not None
    assert [action.duration_s for action in actions] == durations
    assert all(action.action == direction for action in actions)
    models.RobotActionPlan(actions=actions)

@pytest.mark.parametrize('distance_m', [-1, 0, 0.001, 1.21, 1.5, 5, float('inf'), float('nan')])
def test_impossible_distance_returns_none(distance_m: float) -> None:
    assert distance.distance_to_actions('forward', distance_m) is None
