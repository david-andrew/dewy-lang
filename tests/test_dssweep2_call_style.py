"""Bare intra-method calls show no leading dot in call-style warnings; a call that changes
its receiver keeps its `()` with no warning."""
import subprocess

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


def test_intra_method_call_style_no_leading_dot(compiler):
    case = ROOT / 'tests/cases/dssweep2_method_call_style/intra_method_style.dewy'
    result = subprocess.run([compiler, 'check', str(case)], capture_output=True, text=True,
                            timeout=patience(60), check=False)
    assert result.returncode == 0, result.stderr
    assert 'drop the `()`: `peek` gives a value' in result.stderr
    assert 'drop the `()`: `.peek`' not in result.stderr
    assert 'drop the `()`: `.peek_twice` gives a value' in result.stderr
    assert '`.step`' not in result.stderr and '`step`' not in result.stderr
    assert 'write `bump()`: it is called for its side effect' in result.stderr
    assert 'write `.bump()`' not in result.stderr
