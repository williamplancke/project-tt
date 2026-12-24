import pytest

import shared.distance as distance
import shared.models as models

@pytest.fixture(autouse=True)
def fixed_speed(monkeypatch: pytest.MonkeyPatch) -> None:
    # Vaste snelheid, zodat de tests blijven kloppen na het kalibreren.
    monkeypatch.setattr(distance, 'SPEED_M_PER_S', {'forward': 0.15, 'backward': 0.1})

@pytest.mark.parametrize('direction, distance_m, durations', [
    ('forward', 0.15, [1.0]),
    ('backward', 0.15, [1.5]),
    ('forward', 0.3, [2.0]),
    ('forward', 0.31, [1.03, 1.03]),
    ('forward', 0.6, [2.0, 2.0]),
    ('forward', 1.5, [2.0] * 5),
])
def test_distance_becomes_valid_plan(direction: str, distance_m: float, durations: list[float]) -> None:
    actions = distance.distance_to_actions(direction, distance_m)

    assert actions is not None
    assert [action.duration_s for action in actions] == durations
    assert all(action.action == direction for action in actions)
    models.RobotActionPlan(actions=actions)

@pytest.mark.parametrize('distance_m', [-1, 0, 0.001, 1.6, 5, float('inf'), float('nan')])
def test_impossible_distance_returns_none(distance_m: float) -> None:
    assert distance.distance_to_actions('forward', distance_m) is None
