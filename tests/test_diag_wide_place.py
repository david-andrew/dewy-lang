"""The dewy_reader arity error points to the written place parameter in hover."""

import pytest

from tests.support import ROOT
from tests.test_diag_precond_escape import assert_case_hover


@pytest.mark.parametrize('case', ['named', 'lambda', 'callable', 'early_place'])
def test_wide_place_signature_hover(tmp_path, case):
    original = ROOT / 'tests/cases/diag_wide_place' / f'{case}.dewy'
    assert_case_hover(tmp_path, original, 'at most 32 parameters')
