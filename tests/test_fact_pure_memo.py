"""A pure expression evaluated again on the same operand values is one value (fact_pure_memo.dewy):
a check of `n % 7`, `abs(n)` or `min(a b)` holds for the same expression after it, but not after
an operand is written, nor for a call of a function that reads state it changes."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

CASES = Path(__file__).resolve().parents[1] / 'tests/cases/pure_expression_reuse'


def check(compiler, name: str) -> subprocess.CompletedProcess:
    return subprocess.run([compiler, 'check', str(CASES / f'{name}.dewy')],
                          capture_output=True, text=True, timeout=patience(120))


def test_fact_pure_memo_reuses_pure_results(compiler):  # noqa: F811
    ok = check(compiler, 'asserted_then_used')
    assert ok.returncode == 0, ok.stdout + ok.stderr


def test_fact_pure_memo_keeps_writes_and_impure_calls_apart(compiler):  # noqa: F811
    for name in ('written_between', 'impure_call'):
        bad = check(compiler, name)
        out = bad.stdout + bad.stderr
        assert bad.returncode == 1, out
        assert 'cannot prove index is in bounds' in out
