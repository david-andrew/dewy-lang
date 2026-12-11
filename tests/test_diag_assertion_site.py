"""Editor diagnostics from directive_ops and panic_inventory."""

import shutil

from tests.support import ROOT
from tests.test_diag_precond_escape import assert_case_hover


def test_cross_module_assertion_points_to_callee(tmp_path):
    directory = ROOT / 'tests/cases/diag_assertion_site'
    shutil.copyfile(directory / 'calendar.helper.dewy', tmp_path / 'calendar.helper.dewy')
    message = assert_case_hover(tmp_path, directory / 'cross_module.dewy',
                                'replace the assertion at that line')
    assert 'calendar.helper.dewy:5:' in message
