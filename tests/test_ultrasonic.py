import runpy
import sys
import types
import unittest.mock
from pathlib import Path

import pytest


def test_ultrasonic_smoke_script(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    vendor = types.ModuleType('Hiwonder_IIC')
    bus = object()
    sonar = unittest.mock.Mock()
    sonar.getDistance.side_effect = [20, 40, 6553.5, 0] + [40] * 16
    vendor.IIC = unittest.mock.Mock(return_value=bus)
    vendor.I2CSonar = unittest.mock.Mock(return_value=sonar)
    sleep_ms = unittest.mock.Mock()
    monkeypatch.setitem(sys.modules, 'Hiwonder_IIC', vendor)
    monkeypatch.setattr('time.sleep_ms', sleep_ms, raising=False)
    script = Path(__file__).resolve().parents[1] / 'esp32' / 'ultrasonic_smoke.py'

    runpy.run_path(str(script), run_name='__main__')

    vendor.IIC.assert_called_once_with(1)
    vendor.I2CSonar.assert_called_once_with(bus)
    assert sonar.getDistance.call_count == 20
    assert sleep_ms.call_args_list == [unittest.mock.call(250)] * 20
    lines = capsys.readouterr().out.splitlines()
    assert lines[:4] == [
        '1: 200 mm',
        '2: 400 mm',
        '3: No valid distance reading (raw: 6553.5 cm)',
        '4: No valid distance reading (raw: 0 cm)',
    ]
    assert len(lines) == 20
