import socket
import unittest.mock as mock

import fastapi.testclient as testclient
import pytest

import cli.main as cli
import gui.main as gui
import shared.emergency as emergency
import shared.messaging as messaging
import shared.models as models
import shared.proposal_store as ps
import shared.runner as runner

PLAN = models.RobotActionPlan(actions=[
    models.SimpleRobotAction(action=models.Action.SIT_DOWN),
    models.SimpleRobotAction(action=models.Action.HANDSHAKE),
])

@pytest.fixture(autouse=True)
def stop_requested(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(emergency, 'STOP_PAUSE_S', 0)
    emergency.STOP_REQUESTED.set()
    yield
    emergency.STOP_REQUESTED.clear()

def test_stop_reaches_robot(monkeypatch: pytest.MonkeyPatch) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as robot:
        robot.bind(('127.0.0.1', 0))
        robot.settimeout(1)
        monkeypatch.setattr(emergency.config, 'robot_ip', '127.0.0.1')
        monkeypatch.setattr(emergency.config, 'robot_udp_port', robot.getsockname()[1])
        monkeypatch.setattr(emergency, 'STOP_TIMEOUT_S', 0.1)

        assert not emergency.emergency_stop()
        assert robot.recv(128) == b'STOP'

def test_one_confirmation_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(emergency, 'send_stop', mock.Mock(side_effect=[False, True, False]))

    assert emergency.emergency_stop()

def test_no_action_is_sent_after_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = mock.MagicMock()
    monkeypatch.setattr(messaging, 'open_connection', mock.Mock(return_value=connection))

    results = runner.execute_plan(PLAN)

    assert [result.status for result in results] == [models.StatusKind.REJECTED]
    connection.__enter__().channel().basic_publish.assert_not_called()

def test_web_stop_button(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(emergency, 'emergency_stop', mock.Mock(return_value=True))
    client = testclient.TestClient(gui.app)

    assert 'action="/stop"' in client.get('/').text
    assert 'De hond bevestigt' in client.post('/stop').text

def test_new_plan_works_after_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, 'execute_plan', mock.Mock(return_value=[]))

    testclient.TestClient(gui.app).post('/execute', data={'token': str(ps.save_proposal(PLAN))})

    assert not emergency.STOP_REQUESTED.is_set()

def test_ctrl_c_stops_robot(monkeypatch: pytest.MonkeyPatch) -> None:
    stop = mock.Mock(return_value=True)
    monkeypatch.setattr(emergency, 'emergency_stop', stop)
    monkeypatch.setattr('builtins.input', mock.Mock(return_value='YES'))
    monkeypatch.setattr(cli.planner, 'plan_from_text', mock.Mock(return_value=PLAN))
    monkeypatch.setattr(messaging, 'send_action', mock.Mock(side_effect=KeyboardInterrupt))

    cli.handle_instruction('Ga zitten')

    stop.assert_called_once()
