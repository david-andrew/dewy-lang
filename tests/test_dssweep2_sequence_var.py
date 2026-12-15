"""Custom-sequence loop diagnostics never leak internal `__sequence*` locals."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]


def test_sequence_loop_hides_internal_index_name(compiler):  # noqa: F811
    src = ROOT / 'tests/cases/dssweep2_sequence_var_msg/sequence_loop_refinement.dewy'
    res = subprocess.run([compiler, 'check', str(src)], capture_output=True, text=True, timeout=patience(60))
    out = res.stdout + res.stderr
    assert res.returncode != 0
    assert 'note: the value is between 0 and 2' in out
    assert '__sequence' not in out
