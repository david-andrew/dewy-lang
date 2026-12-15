"""A labeled generator's `lazy_` node is no declaration (decl_rows.dewy, decl_info): asking
for its effect row or slot, as the witness does for a failing proof in its body, finds none."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

CASES = Path(__file__).resolve().parents[1] / 'tests/cases/generator_decl_rows'


def check(compiler, name: str) -> subprocess.CompletedProcess:
    return subprocess.run([compiler, 'check', str(CASES / f'{name}.dewy')],
                          capture_output=True, text=True, timeout=patience(120))


def test_decl_rows_labeled_generator(compiler):  # noqa: F811
    assert check(compiler, 'labeled_guarded_index').returncode == 0
    bad = check(compiler, 'labeled_unproven_index')
    out = bad.stdout + bad.stderr
    assert bad.returncode == 1, out
    assert 'cannot prove index is in bounds' in out
    assert 'panic' not in out and 'internal compiler error' not in out
