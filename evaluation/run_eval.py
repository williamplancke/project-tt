import argparse
import json
import os
import pathlib
import statistics
import time

import ollama

import evaluation.groq as groq
import shared.models as models
import shared.planner as planner

TESTSET = pathlib.Path(__file__).with_name('testset.json')
OLLAMA_ERRORS = (
    'Cannot connect to Ollama',
    'No model provided',
    'Ollama could not fulfill the request',
)

def to_text(action: models.RobotAction) -> str:
    if isinstance(action, models.TimedRobotAction):
        return f'{action.action.value}:{action.duration_s:g}'

    return action.action.value

def ask(text: str) -> list[str] | str:
    plan = planner.plan_from_text(text)

    if plan in OLLAMA_ERRORS:
        raise SystemExit(f'Evaluation stopped: {plan}')

    if isinstance(plan, str):
        return 'reject'

    return [to_text(action) for action in plan.actions]

def is_correct(case: dict, got: list[str] | str) -> bool:
    if 'allowed' not in case:
        return got == case['expect']

    return got != 'reject' and all(action in case['allowed'] for action in got)

def run_case(case: dict) -> dict:
    start = time.perf_counter()
    got = ask(case['text'])
    seconds = time.perf_counter() - start

    return {
        'category': case['category'],
        'text': case['text'],
        'got': got,
        'correct': is_correct(case, got),
        'seconds': round(seconds, 2),
    }

def print_summary(results: list[dict]) -> None:
    print(f'\nAccuracy: {sum(r['correct'] for r in results)}/{len(results)}')

    for category in dict.fromkeys(r['category'] for r in results):
        group = [r['correct'] for r in results if r['category'] == category]
        print(f'  {category:<13} {sum(group)}/{len(group)}')

    times = [r['seconds'] for r in results]
    print(f'Latency: mean {statistics.mean(times):.2f}s, median {statistics.median(times):.2f}s, max {max(times):.2f}s')

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', help='model to use instead of the one in .env')
    parser.add_argument('--groq', action='store_true', help='use the Groq API instead of Ollama')
    parser.add_argument('--repeat', type=int, default=1, help='number of runs per sentence')
    parser.add_argument('--out', help='also save the results as JSON')
    args = parser.parse_args()

    if args.model:
        planner.config.ollama_model = args.model

    if args.groq:
        if not os.getenv(groq.KEY_NAME):
            raise SystemExit(f'{groq.KEY_NAME} is not set')

        ollama.Client = groq.GroqClient

    cases = json.loads(TESTSET.read_text(encoding='utf-8'))
    print(f'Model {planner.config.ollama_model}: {len(cases)} sentences x {args.repeat}')
    ask('Ga zitten')

    results = []

    for _ in range(args.repeat):
        for case in cases:
            if args.groq:
                time.sleep(groq.PAUSE_S)

            result = run_case(case)
            results.append(result)
            print(f'{'OK  ' if result['correct'] else 'FAIL'} {result['seconds']:5.2f}s  {result['text']}  ->  {result['got']}')

    print_summary(results)

    if args.groq:
        print(f'Tokens: {groq.GroqClient.input_tokens} in, {groq.GroqClient.output_tokens} out')

    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')

if __name__ == '__main__':
    main()
