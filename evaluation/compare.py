'''Vergelijk resultaten van run_eval.py in één tabel (markdown), één rij per bestand.

Starten vanuit de projectmap:
    python -m evaluation.run_eval --model qwen3:4b --out evaluation/results/qwen3-4b.json
    python -m evaluation.compare evaluation/results/*.json
'''
import argparse
import glob
import json
import pathlib
import statistics

def score(results: list[dict]) -> str:
    return f'{sum(r['correct'] for r in results)}/{len(results)}'

def to_table(runs: dict[str, list[dict]]) -> str:
    '''runs: naam van het model -> resultaten uit run_eval.py.'''
    categories = list(dict.fromkeys(r['category'] for results in runs.values() for r in results))
    header = ['model', 'totaal', *categories, 'mediaan', 'max']
    rows = [header, ['---'] * len(header)]

    for name, results in runs.items():
        times = [r['seconds'] for r in results]
        rows.append([
            name,
            score(results),
            *(score([r for r in results if r['category'] == category]) for category in categories),
            f'{statistics.median(times):.2f}s',
            f'{max(times):.2f}s',
        ])

    return '\n'.join(f'| {' | '.join(row)} |' for row in rows)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('files', nargs='+', help='JSON-bestanden van run_eval.py --out')
    args = parser.parse_args()

    # PowerShell vult *.json niet zelf in, dus doen we dat hier.
    paths = [pathlib.Path(path) for pattern in args.files for path in sorted(glob.glob(pattern))]

    if not paths:
        print('Geen resultaten gevonden')
        return

    print(to_table({path.stem: json.loads(path.read_text(encoding='utf-8')) for path in paths}))

if __name__ == '__main__':
    main()
