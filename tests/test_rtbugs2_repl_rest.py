"""compiler/repl_ops.dewy: a file loaded at the prompt checks its rest functions only through
their instances, so calls at the prompt gather their arguments (also with a list global of the
rest parameter's name, as the decimal writers' scan once tripped on)."""
import os
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def piped(compiler, tmp_path, source, text):
    (tmp_path / 'a.dewy').write_text(source)
    return subprocess.run([compiler, '-i', 'a.dewy'], cwd=tmp_path, input=text + ':quit\n',
                          capture_output=True, text=True, timeout=patience(60), check=False,
                          env={**os.environ, 'TMPDIR': str(tmp_path), 'DEWY_REPL_HISTORY': ''})


def test_rest_function_called_at_the_prompt(compiler, tmp_path):
    ran = piped(compiler, tmp_path, 'tot = (...xs:array<int>):>int => xs.length + sum(xs)\n', 'tot(1 2)\ntot()\n')
    assert ran.returncode == 0 and not ran.stderr, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['5', '0']


def test_rest_parameter_named_like_a_list_global(compiler, tmp_path):
    source = 'let xs = [10 20 30]\ntot = (...xs:array<int>):>int => xs.length\n'
    ran = piped(compiler, tmp_path, source, 'tot(1 2)\nxs.length\n')
    assert ran.returncode == 0 and not ran.stderr, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['2', '3']
