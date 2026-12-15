"""The documented linear-algebra example propagates failures through main."""
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


def test_numeric_example(compiler, tmp_path):
    guide = (ROOT / 'docs/LANGUAGE.md').read_text()
    start = guide.index('let values:array<float64> = [3.0 1.0 1.0 2.0]')
    source = guide[guide.rfind('```dewy', 0, start) + len('```dewy'):guide.index('```', start)]
    path = tmp_path / 'numeric.dewy'
    path.write_text(source)
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stderr


@pytest.mark.parametrize('top_level', [True, False], ids=['script', 'main'])
def test_numeric_example_entry_error_boundary(compiler, tmp_path, top_level):
    path = tmp_path / 'failure.dewy'
    prefix = 'Oops:type = type of error\nfail = ():>int64|Oops => Oops\n'
    body = 'let value = fail() or_throw\nprintl(value)\n'
    path.write_text(prefix + (body if top_level else 'main = () => {\n' + body + '}\n'))
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 1, ran.stderr
    assert ran.stderr.strip() == 'error: Oops', ran.stderr
    assert ran.stdout == ''
