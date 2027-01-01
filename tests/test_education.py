"""Check pedagogical conventions without requiring a running broker."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_no_nested_functions():
    for path in ROOT.rglob("*.py"):
        if {'venv', '.venv'}.intersection(path.parts):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nested = [child for child in ast.walk(node)
                          if child is not node and isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))]
                assert not nested, f"Nested function in {path.name}: {node.name}"


def test_two_queue_topology():
    source = (ROOT / 'shared' / 'messaging.py').read_text(encoding="utf-8")
    assert "exchange=''" in source or 'exchange=""' in source
    assert "exchange_declare" not in source
    assert "queue_bind" not in source
