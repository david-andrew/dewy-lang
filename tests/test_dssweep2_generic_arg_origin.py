"""Generic call mismatch says which other argument bound the type parameter."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]


def test_generic_arg_origin_explicit_vs_inferred(compiler, tmp_path):  # noqa: F811
    inferred = ROOT / 'tests/cases/dssweep2_generic_arg_origin/literal_then_typed.dewy'
    res = subprocess.run([compiler, 'check', str(inferred)], capture_output=True, text=True, timeout=patience(60))
    out = res.stdout + res.stderr
    assert res.returncode != 0
    assert "argument 'a' expects string, found int (`T` is `string` from argument 'b')" in out

    explicit = tmp_path / 'explicit.dewy'
    explicit.write_text('same = <T>(a:T b:T):>array<T> => [a b]\nmain = ():>void => printl(same<string>(1 "hi"))\n')
    res2 = subprocess.run([compiler, 'check', str(explicit)], capture_output=True, text=True, timeout=patience(60))
    out2 = res2.stdout + res2.stderr
    assert res2.returncode != 0
    assert "argument 'a' expects string, found int" in out2
    assert "from argument 'b'" not in out2
