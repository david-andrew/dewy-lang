"""Value-comparison repair from checker_type_names in editor diagnostics."""

from tests.support import ROOT
from tests.test_diag_precond_escape import assert_case_hover


def test_type_test_of_value_field_suggests_inequality(tmp_path):
    case = ROOT / 'tests/cases/diag_member_inequality/field_test.dewy'
    message = assert_case_hover(tmp_path, case, 'is a value field')
    assert 'not =? other.major' in message
