"""Type-independent generic specialization errors report once; type-dependent ones keep each."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]


def test_generic_specialization_error_dedup(compiler):  # noqa: F811
    dedup_src = ROOT / 'tests/cases/dssweep2_generic_dedup_errors/pool_handle_dedup.dewy'
    res = subprocess.run([compiler, 'check', str(dedup_src)], capture_output=True, text=True, timeout=patience(60))
    out = res.stdout + res.stderr
    assert res.returncode != 0
    assert out.count('error: cannot prove the handle is in the pool') == 1, out

    dep_src = ROOT / 'tests/cases/dssweep2_generic_dedup_errors/type_dependent_bounds_kept.dewy'
    res2 = subprocess.run([compiler, 'check', str(dep_src)], capture_output=True, text=True, timeout=patience(60))
    out2 = res2.stdout + res2.stderr
    assert res2.returncode != 0
    assert out2.count('error: cannot prove index is in bounds') == 2, out2
    assert '`i` could be 2 while `xs.length` is 2' in out2
    assert '`i` could be 5 while `xs.length` is 5' in out2
