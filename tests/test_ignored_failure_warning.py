"""A `void | E` result used as a statement, its failure neither propagated nor handled, is a
warning naming the failure kinds and the ways to take it; `_ =`, `??`, `or_throw` and an explicit
`;` discard are quiet. The warned statement drops the failure as `f();` does; a debug build also
reports a failure it drops on stderr, one line, and goes on (D57 Q5), while a release build is
silent."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAM = '''Oops:type=type of error
Late:type=type of error & [why:string]
risky=(n:int64):>void|Oops|Late=>{
    if n >? 2 return Oops
    if n <? 0 return Late[why="too early"]
}
A=()=>{risky(1) or_throw}
main=()=>{
    A()
    printl"next"
    _ = risky(5)
    risky(6) ?? printl"handled"
    risky(7);
    risky(-1)
    printl"end"
}
'''


def run(compiler, source, *mode):  # noqa: F811
    return subprocess.run([compiler, 'run', *mode, source], capture_output=True, text=True, timeout=patience(120), check=False)


def test_ignored_failure_warns(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text(PROGRAM)
    done = run(compiler, source)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout == 'next\nhandled\nend\n', done.stdout
    warnings = [line for line in done.stderr.splitlines() if 'warning: this gives' in line]
    assert len(warnings) == 2, done.stderr
    assert ':9:5: warning: this gives nothing when it succeeds and Oops | Late when it fails, and the failure is dropped here' in warnings[0]
    assert ':14:5: warning:' in warnings[1]
    assert '`or_throw`' in warnings[0] and '`??`' in warnings[0] and warnings[0].endswith('`_ = f()` or `f();`')
    dropped = [line for line in done.stderr.splitlines() if 'dropped' in line and 'this gives' not in line]
    assert dropped == ['warning: main.dewy:14: dropped Late[why="too early"]'], done.stderr


def test_release_drops_silently(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text(PROGRAM)
    done = run(compiler, source, '--release')
    assert done.returncode == 0 and done.stdout == 'next\nhandled\nend\n', done.stdout + done.stderr
    assert [line for line in done.stderr.splitlines() if 'this gives' not in line] == [], done.stderr
