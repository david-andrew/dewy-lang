"""Runtime checks for shape contracts naming module bindings and captured locals."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def run(compiler, tmp_path, source, *args):
    path = tmp_path / 'program.dewy'
    path.write_text(source)
    return subprocess.run([compiler, *args, path.name], cwd=tmp_path,
                          capture_output=True, text=True, timeout=patience(60))


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_module_binding_shape_runtime_check(compiler, tmp_path, release):
    args = ['run', '--release'] if release else ['run']
    bad = '''$runtime_checks
make_lines = () => ["ab" "cd" "ef"]
lines = make_lines()
size = lines.length
side = (g:array<int64 length=[size size]>):>int => 0
main = () => {
    g0 = ones<int64>(size + 1 size)
    printl(side(g0))
}
'''
    r = run(compiler, tmp_path, bad, *args)
    assert r.returncode == 101 and 'refinement failed' in r.stderr and 'size' in r.stderr, r.stdout + r.stderr


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_captured_local_shape_runtime_check(compiler, tmp_path, release):
    args = ['run', '--release'] if release else ['run']
    bad = '''$runtime_checks
main = () => {
    rows = 3
    cols = 4
    outer = () => {
        g0 = ones<int>(rows + 1 cols)
        count = (g:array<int length=[rows cols]>) => g[0 0]
        count(g0)
    }
    printl(outer())
}
'''
    r = run(compiler, tmp_path, bad, *args)
    assert r.returncode == 101 and 'refinement failed' in r.stderr and 'rows' in r.stderr, r.stdout + r.stderr


def test_captured_local_escape_runtime_check_rejected(compiler, tmp_path):
    source = '''$runtime_checks
make_counter = (rows:int cols:int) => (g:array<int length=[rows cols]>) => g[0 0]
main = () => {
    f = make_counter(3 4)
    printl(f(ones<int>(3 4)))
}
'''
    r = run(compiler, tmp_path, source, 'build', '-o', 'program')
    assert r.returncode != 0 and 'cannot be checked at run time outside the function' in r.stderr, r.stdout + r.stderr
