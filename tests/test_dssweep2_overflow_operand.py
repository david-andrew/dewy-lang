"""Overflow notes blame the unbounded operand rather than an already-refined one."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]


def test_overflow_blames_unbounded_field_not_refined_index(compiler):  # noqa: F811
    for name in ('unbounded_field_operand.dewy', 'reversed_unbounded_field_operand.dewy'):
        src = ROOT / 'tests/cases/dssweep2_overflow_operand_note' / name
        res = subprocess.run([compiler, 'check', str(src)], capture_output=True, text=True, timeout=patience(60))
        out = res.stdout + res.stderr
        assert res.returncode != 0
        assert 'note: nothing bounds `s.first` here' in out
        assert 'nothing bounds `index`' not in out
