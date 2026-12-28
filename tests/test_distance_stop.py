import pathlib
import runpy
import sys
import types
import unittest.mock

import pytest


@pytest.fixture
def firmware(monkeypatch: pytest.MonkeyPatch) -> dict:
    for name in ('Hiwonder', 'network', 'HW_MechDog'):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    sys.modules['HW_MechDog'].MechDog = unittest.mock.Mock
    path = pathlib.Path(__file__).resolve().parents[1] / 'esp32' / 'main.py'
    execute_command = runpy.run_path(str(path))['execute_command']

    return execute_command.__globals__


@pytest.mark.parametrize(('reading_cm', 'distance_mm'), [(42, 420), (42.7, 427)])
def test_read_distance_does_not_move(firmware: dict, reading_cm: int | float, distance_mm: int) -> None:
    robot = unittest.mock.Mock()
    sonar = unittest.mock.Mock()
    sonar.getDistance.return_value = reading_cm

    assert firmware['execute_command']('DISTANCE', robot, sonar) == (f'OK:DISTANCE:{distance_mm}', True)
    assert robot.mock_calls == []


@pytest.mark.parametrize(
    ('reading', 'error'),
    [
        (None, 'NO_READING'),
        (0, 'OUT_OF_RANGE:0'),
        (6553.5, 'NO_VALID_ECHO:6553.5'),
        (401, 'OUT_OF_RANGE:401'),
        (float('nan'), 'OUT_OF_RANGE:nan'),
        (True, 'INVALID_READING_TYPE'),
        (OSError('I2C unavailable'), 'I2C_READ_FAILED'),
    ],
)
def test_distance_query_reports_sensor_failure(firmware: dict, reading: object, error: str) -> None:
    robot = unittest.mock.Mock()
    sonar = unittest.mock.Mock()
    sonar.getDistance.side_effect = [reading]

    assert firmware['execute_command']('DISTANCE', robot, sonar) == (
        f'ERROR:DISTANCE_UNAVAILABLE:{error}', True,
    )
    robot.move.assert_not_called()


def test_distance_query_reports_missing_sensor(firmware: dict) -> None:
    assert firmware['execute_command']('DISTANCE', unittest.mock.Mock()) == (
        'ERROR:DISTANCE_UNAVAILABLE:SENSOR_NOT_INITIALIZED', True,
    )


@pytest.mark.parametrize(
    ('reading', 'expected'),
    [(20, 'OK:DISTANCE_STOP:200'), (None, 'ERROR:DISTANCE_UNAVAILABLE'), (6553.5, 'ERROR:DISTANCE_UNAVAILABLE')],
)
def test_guard_does_not_start_without_clear_reading(firmware: dict, reading: int | float | None, expected: str) -> None:
    robot = unittest.mock.Mock()
    sonar = unittest.mock.Mock()
    sonar.getDistance.return_value = reading

    assert firmware['execute_command']('FORWARD:1.0:200', robot, sonar) == (expected, True)
    robot.move.assert_not_called()


@pytest.mark.parametrize(
    ('reading', 'expected'),
    [(18, 'OK:DISTANCE_STOP:180'), (OSError('I2C unavailable'), 'ERROR:DISTANCE_UNAVAILABLE')],
)
def test_guard_stops_after_threshold_or_sensor_failure(
    firmware: dict,
    monkeypatch: pytest.MonkeyPatch,
    reading: int | OSError,
    expected: str,
) -> None:
    robot = unittest.mock.Mock()
    sonar = unittest.mock.Mock()
    sonar.getDistance.side_effect = [35, reading]
    clock = unittest.mock.Mock()
    clock.ticks_diff.side_effect = [0, 50]
    monkeypatch.setitem(firmware, 'time', clock)

    assert firmware['execute_command']('FORWARD:1.0:200', robot, sonar) == (expected, True)
    assert robot.move.call_args_list == [unittest.mock.call(40, 0), unittest.mock.call(0, 0)]
    clock.sleep_ms.assert_called_once_with(50)


def test_guard_times_out_without_confirming_threshold(firmware: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    robot = unittest.mock.Mock()
    sonar = unittest.mock.Mock()
    sonar.getDistance.return_value = 35
    clock = unittest.mock.Mock()
    clock.ticks_diff.side_effect = [0, 50, 50, 100]
    monkeypatch.setitem(firmware, 'time', clock)

    assert firmware['execute_command']('FORWARD:0.1:200', robot, sonar) == ('ERROR:DISTANCE_NOT_REACHED', True)
    assert robot.move.call_args_list == [unittest.mock.call(40, 0), unittest.mock.call(0, 0)]
