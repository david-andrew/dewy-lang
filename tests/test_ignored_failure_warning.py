"""A `void | E` result used as a statement, its failure neither propagated nor handled, is a
warning naming the failure kinds and the ways to take it; `_ =`, `??`, `or_throw` and an explicit `;` discard are quiet;
the warned statement drops the failure as `f();` does."""
import subprocess

from tests.support import compiler  # noqa: F401

PROGRAM = '''Oops:type=type of error
Late:type=type of error
risky=(n:int64):>void|Oops|Late=>{
    if n >? 2 return Oops
    if n <? 0 return Late
}
A=()=>{risky(1) or_throw}
main=()=>{
    A()
    printl"next"
    _ = risky(5)
    risky(6) ?? printl"handled"
    risky(7);
}
'''


def test_ignored_failure_warns(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text(PROGRAM)
    run = subprocess.run([compiler, 'run', source], capture_output=True, text=True, timeout=120, check=False)
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.split('\n')[:2] == ['next', 'handled'], run.stdout
    warnings = [line for line in run.stderr.splitlines() if 'warning:' in line]
    assert len(warnings) == 1, run.stderr
    assert ':9:5: warning: this gives nothing when it succeeds and Oops | Late when it fails, and the failure is ignored here' in warnings[0]
    assert '`or_throw`' in warnings[0] and '`??`' in warnings[0] and '`_ = f()`' in warnings[0]
