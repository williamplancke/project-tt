'''Stuur elke zin uit testset.json door de planner en meet nauwkeurigheid en latentie.

Starten vanuit de projectmap:
    python -m evaluation.run_eval
    python -m evaluation.run_eval --model qwen3:4b --repeat 3 --out evaluation/results.json
'''
import argparse
import json
import pathlib
import statistics
import time

import shared.models as models
import shared.planner as planner

TESTSET = pathlib.Path(__file__).with_name('testset.json')
# De planner geeft ook deze meldingen als tekst terug, maar dat zijn geen afgewezen zinnen.
OLLAMA_ERRORS = (
    'Cannot connect to Ollama',
    'No model provided',
    'Ollama could not fulfill the request',
)

def to_text(action: models.RobotAction) -> str:
    '''RobotAction -> 'forward:0.5' of 'sit_dowm', zoals in de testset.'''
    if isinstance(action, models.TimedRobotAction):
        return f'{action.action.value}:{action.duration_s:g}'

    return action.action.value

def ask(text: str) -> list[str] | str:
    '''Geeft de lijst acties terug, of 'reject' als de planner de zin afwijst.'''
    plan = planner.plan_from_text(text)

    if plan in OLLAMA_ERRORS:
        raise SystemExit(f'Meting gestopt: {plan}')

    if isinstance(plan, str):
        return 'reject'

    return [to_text(action) for action in plan.actions]

def is_correct(case: dict, got: list[str] | str) -> bool:
    if 'allowed' not in case:
        return got == case['expect']

    # Open opdracht: elk plan is goed zolang het alleen toegelaten acties gebruikt.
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
    print(f'\nNauwkeurigheid: {sum(r['correct'] for r in results)}/{len(results)}')

    for category in dict.fromkeys(r['category'] for r in results):
        group = [r['correct'] for r in results if r['category'] == category]
        print(f'  {category:<13} {sum(group)}/{len(group)}')

    times = [r['seconds'] for r in results]
    print(f'Latentie: gemiddeld {statistics.mean(times):.2f}s, mediaan {statistics.median(times):.2f}s, max {max(times):.2f}s')

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', help='ander Ollama-model dan in .env')
    parser.add_argument('--repeat', type=int, default=1, help='aantal keer per zin')
    parser.add_argument('--out', help='resultaten ook als JSON opslaan')
    args = parser.parse_args()

    if args.model:
        planner.config.ollama_model = args.model

    cases = json.loads(TESTSET.read_text(encoding='utf-8'))
    print(f'Model {planner.config.ollama_model}: {len(cases)} zinnen x {args.repeat}')
    ask('Ga zitten')  # eerste vraag laadt het model; niet meetellen

    results = []

    for _ in range(args.repeat):
        for case in cases:
            result = run_case(case)
            results.append(result)
            print(f'{'OK  ' if result['correct'] else 'FOUT'} {result['seconds']:5.2f}s  {result['text']}  ->  {result['got']}')

    print_summary(results)

    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')

if __name__ == '__main__':
    main()
