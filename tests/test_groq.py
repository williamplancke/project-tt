import unittest.mock as mock

import httpx
import ollama
import pytest

import evaluation.groq as groq
import evaluation.run_eval as run_eval

@pytest.fixture(autouse=True)
def groq_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(groq.KEY_NAME, 'test')
    monkeypatch.setattr(ollama, 'Client', groq.GroqClient)

def fake_answer(monkeypatch: pytest.MonkeyPatch, status: int, body: dict) -> mock.Mock:
    post = mock.Mock(return_value=httpx.Response(status, json=body))
    monkeypatch.setattr(httpx, 'post', post)

    return post

def test_answer_becomes_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    post = fake_answer(monkeypatch, 200, {
        'choices': [{'message': {'content': '{"actions": [{"action": "sit_dowm"}]}'}, 'finish_reason': 'stop'}],
        'usage': {'prompt_tokens': 10, 'completion_tokens': 5},
    })

    assert run_eval.ask('Ga zitten') == ['sit_dowm']
    schema = post.call_args.kwargs['json']['response_format']['json_schema']
    assert schema['strict']
    assert schema['schema']['additionalProperties'] is False

def test_invalid_json_counts_as_reject(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_answer(monkeypatch, 400, {'error': {'code': 'json_validate_failed'}})

    assert run_eval.ask('Spring op de tafel') == 'reject'

@pytest.mark.parametrize('status, code', [(400, 'other'), (401, 'invalid_api_key'), (429, 'rate_limit_exceeded')])
def test_api_error_stops_evaluation(monkeypatch: pytest.MonkeyPatch, status: int, code: str) -> None:
    fake_answer(monkeypatch, status, {'error': {'code': code}})

    with pytest.raises(SystemExit):
        run_eval.ask('Ga zitten')
