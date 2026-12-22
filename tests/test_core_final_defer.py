"""An inferred function's last defer cannot pass a dropped error to its caller."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('release', [False, True])
def test_final_defer_warns(compiler, tmp_path, release):
    path = tmp_path / 'main.dewy'
    path.write_text('''Oops:type = type of error
fail = ():>void | Oops => { printl("cleanup"); return Oops }
main = () => {
    defer { fail() }
}
''')
    out = tmp_path / 'main'
    flags = ['--release'] if release else []
    build = subprocess.run([compiler, 'build', path, '-o', out, *flags],
                           capture_output=True, text=True, timeout=patience(60))
    assert build.returncode == 0, build.stderr + build.stdout
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0 and run.stdout == 'cleanup\n', run.stderr
    assert 'Oops when it fails, and the failure is dropped here' in build.stderr, build.stderr
    if release:
        assert run.stderr == ''
    else:
        assert 'main.dewy:4: dropped Oops' in run.stderr, run.stderr
