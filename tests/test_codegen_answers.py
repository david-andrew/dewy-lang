"""Programs whose compiled code once gave a wrong answer (tests/cases/codegen_answers,
element_order and vector_index), also in a debug build (-g), which the golden cases leave out.

The causes were in checker_indexes, facts_capture, facts_lifecycle, facts_routes,
facts_slice_prep, integer_conversions, loops_vector_emit, lower_analysis, lower_group,
math_ops, opt_cleanup, opt_returns, opt_rewrite, x64_allocate, x64_baseline and x64_emit.
type_ops and witness_ops word and size the bounds of a vector's index."""
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

FOLDERS = ['codegen_answers', 'element_order', 'vector_index']
CASES = [case for folder in FOLDERS for case in sorted((Path(__file__).parent / 'cases' / folder).glob('*.dewy'))
         if case.with_suffix('.out').exists() and '# exit:' not in case.read_text()]


@pytest.mark.parametrize('case', CASES, ids=lambda p: p.stem)
def test_debug_build(compiler, tmp_path, case):  # noqa: F811
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', case, '-g', '-o', binary], capture_output=True, text=True,
                           timeout=patience(90))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout == case.with_suffix('.out').read_text()
