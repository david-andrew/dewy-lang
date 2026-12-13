"""Editor diagnostics from directive_ops and panic_inventory."""

import shutil

from tests.support import ROOT
from tests.test_diag_precond_escape import assert_case_hover


def test_cross_module_assertion_names_the_called_function(tmp_path):
    # (a client sees the function it called, never the module's file, line or fields)
    directory = ROOT / 'tests/cases/diag_assertion_site'
    shutil.copyfile(directory / 'calendar.helper.dewy', tmp_path / 'calendar.helper.dewy')
    message = assert_case_hover(tmp_path, directory / 'cross_module.dewy',
                                'calling `next` may panic: a check inside `next` in its module')
    assert 'calendar.helper.dewy' not in message and 'pending' not in message, message
