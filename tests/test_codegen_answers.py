"""Programs whose compiled code once gave a wrong answer (tests/cases/codegen_answers), also in a
debug build (-g), which the golden cases leave out.

The causes were in integer_conversions, math_ops, opt_cleanup, opt_returns, opt_rewrite,
x64_baseline and x64_emit."""
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

CASES = sorted((Path(__file__).parent / 'cases' / 'codegen_answers').glob('*.dewy'))


@pytest.mark.parametrize('case', CASES, ids=lambda p: p.stem)
def test_debug_build(compiler, tmp_path, case):  # noqa: F811
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', case, '-g', '-o', binary], capture_output=True, text=True,
                           timeout=patience(90))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout == case.with_suffix('.out').read_text()
