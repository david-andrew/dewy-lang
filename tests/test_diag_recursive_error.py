"""Conditional results (checker_conditionals, checks_cond_hooks) and one_off_errors."""

import subprocess

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_diag_precond_escape import assert_case_hover
from tests.waiting import patience


CASES = ROOT / 'tests/cases/diag_recursive_error'


def test_recursive_conditional_result(compiler):
    result = subprocess.run([compiler, 'run', CASES / 'tail.dewy'],
                            text=True, capture_output=True, check=True, timeout=patience(30))
    assert result.stdout == (CASES / 'tail.out').read_text()


def test_later_error_shape_hover(tmp_path):
    assert_case_hover(tmp_path, CASES / 'later_shape.dewy', 'no error in this program matches')
