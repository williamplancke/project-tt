import runpy
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest

from config import ROBOT_ID
from models import ACTION_GROUPS, RobotActionPlan, RobotCommand
from robot_bridge import to_udp_message
from robot_consumer import validate_command


@pytest.fixture
def execute_command(monkeypatch):
    for name in ('Hiwonder', 'network', 'HW_MechDog'):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules['HW_MechDog'].MechDog = Mock
    firmware_path = Path(__file__).resolve().parents[1] / 'esp32' / 'main.py'
    return runpy.run_path(str(firmware_path))['execute_command']


@pytest.mark.parametrize('action', ACTION_GROUPS)
def test_named_action_group_reaches_firmware(action, execute_command):
    plan = RobotActionPlan.model_validate({'actions': [{'action': action}]})
    command = RobotCommand(robot_id=ROBOT_ID, **plan.actions[0].model_dump())
    validated = validate_command(command.model_dump_json().encode('utf-8'))
    mechdog = Mock()

    wire_message = to_udp_message(validated)
    assert wire_message == action.upper()
    assert execute_command(wire_message, mechdog) == (f'OK:{action.upper()}', True)
    mechdog.action_run.assert_called_once_with(action)
