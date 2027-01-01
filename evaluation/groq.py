import os
import typing

import httpx
import ollama

URL = 'https://api.groq.com/openai/v1/chat/completions'
KEY_NAME = 'GROQ_API_KEY'
PAUSE_S = 8
TIMEOUT_S = 60
INVALID_JSON = 'json_validate_failed'

class GroqClient:
    input_tokens = 0
    output_tokens = 0

    def __init__(self, timeout: float | None = None) -> None:
        self.timeout = timeout or TIMEOUT_S

    def __enter__(self) -> typing.Self:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def chat(self, model: str, messages: list[dict], format: dict, options: dict, think: bool) -> ollama.ChatResponse:
        response = httpx.post(
            URL,
            headers={'Authorization': f'Bearer {os.environ[KEY_NAME]}'},
            json={
                'model': model,
                'messages': messages,
                'temperature': options['temperature'],
                'reasoning_effort': 'none' if model.startswith('qwen/') else 'low',
                'response_format': {
                    'type': 'json_schema',
                    'json_schema': {
                        'name': 'plan',
                        'strict': True,
                        'schema': {**format, 'additionalProperties': False},
                    },
                },
            },
            timeout=self.timeout,
        )

        if response.status_code == 400 and response.json()['error'].get('code') == INVALID_JSON:
            return ollama.ChatResponse(
                message=ollama.Message(role='assistant', content=''),
                done_reason=INVALID_JSON,
            )

        if response.status_code != 200:
            print(f'Groq error {response.status_code}: {response.text}')
            raise ollama.ResponseError(response.text, response.status_code)

        body = response.json()
        GroqClient.input_tokens += body['usage']['prompt_tokens']
        GroqClient.output_tokens += body['usage']['completion_tokens']
        choice = body['choices'][0]

        return ollama.ChatResponse(
            message=ollama.Message(role='assistant', content=choice['message']['content']),
            done_reason=choice['finish_reason'],
        )
