import evaluation.compare as compare

def result(category: str, correct: bool, seconds: float) -> dict:
    return {'category': category, 'correct': correct, 'seconds': seconds}

def test_table_has_one_row_per_model() -> None:
    table = compare.to_table({
        'small': [result('clear', True, 0.2), result('sequence', False, 0.4)],
        'large': [result('clear', True, 1), result('sequence', True, 3)],
    })

    assert table.splitlines() == [
        '| model | total | clear | sequence | median | max |',
        '| --- | --- | --- | --- | --- | --- |',
        '| small | 1/2 | 1/1 | 0/1 | 0.30s | 0.40s |',
        '| large | 2/2 | 1/1 | 1/1 | 2.00s | 3.00s |',
    ]
