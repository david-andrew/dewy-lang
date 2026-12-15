"""Exercise loop lowering, checking, intrinsics and proofs together.

Compiler leaves exercised here include parser_loops, checker_state,
checker_for_loops, checker_loops, checker_loop_routes, checker_expr,
intrinsic_expressions, facts_pushes and facts_capture.
"""

import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_diag_precond_escape import assert_case_hover
from tests.waiting import patience

CASES = ROOT / 'tests/cases/loop_exit_resize'


@pytest.mark.parametrize('case', sorted(CASES.glob('*.out')), ids=lambda case: case.stem)
def test_loop_exit_resize_with_proof_checks(compiler, tmp_path, case):
    binary = tmp_path / case.stem
    subprocess.run([compiler, '--internal-proof-check', 'build', case.with_suffix('.dewy'), '-o', binary],
                   check=True, capture_output=True, timeout=patience(60))
    run = subprocess.run([binary], check=True, capture_output=True, text=True, timeout=patience(10))
    assert run.stdout == case.read_text()
    assert run.stderr == ''


@pytest.mark.parametrize('name, live_hint', [('bounded_zip_guard', False), ('branch_may_repeat', True)])
def test_loop_exit_resize_hover(tmp_path, name, live_hint):
    message = assert_case_hover(tmp_path, CASES / f'{name}.dewy', '`pop` changes the length')
    assert 'bind a snapshot first' in message
    assert ('loop x in @values' in message) == live_hint
    assert 'leave the loop on every path' in message
