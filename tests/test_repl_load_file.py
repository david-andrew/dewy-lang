"""`dewy -i file.dewy` runs the file, then the prompt with its declarations in scope."""
import os
import subprocess

from tests.repl_pty import run_repl
from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def prompt(compiler, tmp_path, text, name):
    env = {**os.environ, 'TMPDIR': str(tmp_path)}
    return run_repl(compiler, text + ':quit\n', tmp_path, env, args=['-i', name])


def test_file_runs_then_declarations_stay_in_scope(compiler, tmp_path):
    (tmp_path / 'a.dewy').write_text(
        'twice = (x:int) => 2x\nbase = 21\nprintl"loading"\nmain = () => printl"main {twice(base)}"\n')
    ran = prompt(compiler, tmp_path, 'twice(base)\nbase = 5\ntwice(base)\nmain()\n', 'a.dewy')
    assert ran.returncode == 0 and not ran.stderr, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['loading', 'main 42', '42', '10', 'main 10']


def test_file_without_main(compiler, tmp_path):
    (tmp_path / 'b.dewy').write_text('let total = 40\nadd = (x:int) => total + x\n')
    ran = prompt(compiler, tmp_path, 'add(2)\n', 'b.dewy')
    assert ran.returncode == 0 and not ran.stderr, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['42']


def test_failing_file_still_opens_prompt(compiler, tmp_path):
    (tmp_path / 'bad.dewy').write_text('good = 1\nbad = nope + 1\nmain = () => printl"unreachable"\n')
    ran = prompt(compiler, tmp_path, '1+1\n', 'bad.dewy')
    assert ran.returncode == 0 and ran.stdout.splitlines() == ['2'], ran.stdout + ran.stderr
    assert "bad.dewy:2:7: error: unknown name 'nope'" in ran.stderr and 'unreachable' not in ran.stdout


def test_panic_in_main_still_opens_prompt(compiler, tmp_path):
    (tmp_path / 'p.dewy').write_text('value = 7\nmain = () => panic("boom")\n')
    ran = prompt(compiler, tmp_path, 'value\n', 'p.dewy')
    assert ran.returncode == 0 and ran.stdout.splitlines() == ['7'], ran.stdout + ran.stderr
    assert 'panic: boom' in ran.stderr


def test_imports_resolve_from_the_file_directory(compiler, tmp_path):
    (tmp_path / 'sub').mkdir()
    (tmp_path / 'sub' / 'lib.dewy').write_text('offset = 2\n')
    (tmp_path / 'sub' / 'm.dewy').write_text(
        'from lib import offset\nuse = () => offset*2\nmain = () => printl"use={use()}"\n')
    ran = prompt(compiler, tmp_path, 'use()\n', 'sub/m.dewy')
    assert ran.returncode == 0 and not ran.stderr, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['use=4', '4']


def test_missing_file_is_refused(compiler, tmp_path):
    ran = subprocess.run([compiler, '-i', 'nope.dewy'], cwd=tmp_path, capture_output=True,
                         text=True, timeout=patience(30), check=False, stdin=subprocess.DEVNULL)
    assert ran.returncode == 1 and "cannot read 'nope.dewy'" in ran.stderr, ran.stderr


def test_piped_input_reaches_the_prompt(compiler, tmp_path):
    (tmp_path / 'a.dewy').write_text('base = 21\ntwice = (x:int) => 2x\n')
    ran = subprocess.run([compiler, '-i', 'a.dewy'], cwd=tmp_path, input='twice(base)\n:quit\n',
                         capture_output=True, text=True, timeout=patience(60), check=False,
                         env={**os.environ, 'TMPDIR': str(tmp_path), 'DEWY_REPL_HISTORY': ''})
    assert ran.returncode == 0 and ran.stdout.splitlines() == ['42'], ran.stdout + ran.stderr
