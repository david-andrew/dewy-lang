"""Programs whose compiled code once gave a wrong answer (tests/cases/codegen_answers and
element_order), also in a debug build (-g), which the golden cases leave out.

The causes were in integer_conversions, lower_analysis, lower_group, math_ops, opt_cleanup,
opt_returns, opt_rewrite, x64_baseline and x64_emit."""
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

FOLDERS = ['codegen_answers', 'element_order']
CASES = [case for folder in FOLDERS for case in sorted((Path(__file__).parent / 'cases' / folder).glob('*.dewy'))]


@pytest.mark.parametrize('case', CASES, ids=lambda p: p.stem)
def test_debug_build(compiler, tmp_path, case):  # noqa: F811
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', case, '-g', '-o', binary], capture_output=True, text=True,
                           timeout=patience(90))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout == case.with_suffix('.out').read_text()
