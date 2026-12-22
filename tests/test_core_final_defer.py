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


# Bodies that express nothing outside their defers: the defer's place changes nothing.
BODIES = {
    'loop': 'loop i in [0..1) { defer { fail() } }',
    'branch': 'if 1 <? 2 { defer { fail() } }',
    'before_return': 'defer { fail() }\n    return',
    'before_declaration': 'defer { fail() }\n    let _kept = 2',
    'nested': 'defer { defer { fail() } }',
    'if_inside': 'defer { if 1 <? 2 { fail() } else { fail() } }',
    'bare_name': 'defer fail()',
}


@pytest.mark.parametrize('body', BODIES.values(), ids=BODIES)
def test_deferred_failure_reported_anywhere(compiler, tmp_path, body):
    path = tmp_path / 'main.dewy'
    source = '''Oops:type = type of error
fail = ():>void | Oops => { printl("cleanup"); return Oops }
clean = () => {
    BODY
}
main = () => { clean() }
'''.replace('BODY', body)
    path.write_text(source)
    out = tmp_path / 'main'
    build = subprocess.run([compiler, 'build', path, '-o', out], capture_output=True, text=True, timeout=patience(60))
    assert build.returncode == 0, build.stderr + build.stdout
    assert 'Oops when it fails, and the failure is dropped here' in build.stderr, build.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0 and run.stdout == 'cleanup\n', run.stderr
    assert run.stderr.count('dropped Oops') == 1, run.stderr
    path.write_text('$no_implicitly_ignored_errors\n' + source)
    build = subprocess.run([compiler, 'build', path, '-o', out], capture_output=True, text=True, timeout=patience(60))
    assert build.returncode != 0 and 'asks that no failure be dropped unseen' in build.stderr, build.stderr


@pytest.mark.parametrize('body', ['defer { fail(); }', 'defer { _ = fail() }', 'defer { fail() ?? void }',
                                  'defer { printl("x") }'])
def test_final_defer_handled_is_silent(compiler, tmp_path, body):
    path = tmp_path / 'main.dewy'
    path.write_text('''$no_implicitly_ignored_errors
Oops:type = type of error
fail = ():>void | Oops => { printl("cleanup"); return Oops }
spare = () => { fail(); }
main = () => {
    spare()
    if 1 <? 2 { BODY }
}
'''.replace('BODY', body))
    out = tmp_path / 'main'
    build = subprocess.run([compiler, 'build', path, '-o', out], capture_output=True, text=True, timeout=patience(60))
    assert build.returncode == 0 and 'dropped here' not in build.stderr, build.stderr + build.stdout
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0 and run.stderr == '', run.stderr
