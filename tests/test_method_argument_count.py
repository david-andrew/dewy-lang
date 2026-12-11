"""Expose argument_order.dewy method arity in editor diagnostics."""

from tests.support import ROOT
from tests.test_diag_precond_escape import assert_case_hover


def test_method_argument_count_in_hover(tmp_path):
    case = ROOT / 'tests/cases/diag_method_arity/method_argument_count.dewy'
    assert_case_hover(tmp_path, case, 'too many arguments (expected 1)')
