import evaluation.compare as compare

def result(category: str, correct: bool, seconds: float) -> dict:
    return {'category': category, 'correct': correct, 'seconds': seconds}

def test_table_has_one_row_per_model() -> None:
    table = compare.to_table({
        'klein': [result('duidelijk', True, 0.2), result('reeks', False, 0.4)],
        'groot': [result('duidelijk', True, 1), result('reeks', True, 3)],
    })

    assert table.splitlines() == [
        '| model | totaal | duidelijk | reeks | mediaan | max |',
        '| --- | --- | --- | --- | --- | --- |',
        '| klein | 1/2 | 1/1 | 0/1 | 0.30s | 0.40s |',
        '| groot | 2/2 | 1/1 | 1/1 | 2.00s | 3.00s |',
    ]
