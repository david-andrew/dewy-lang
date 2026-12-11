"""The exact_fact_transfer overflow messages are also visible in editor hover."""

import pytest

from tests.support import ROOT
from tests.test_diag_precond_escape import assert_case_hover


@pytest.mark.parametrize('case', ['mixed_step', 'negative_step', 'positive_step'])
def test_unsigned_step_hover(tmp_path, case):
    original = ROOT / 'tests/cases/diag_unsigned_steps' / f'{case}.dewy'
    message = assert_case_hover(tmp_path, original, 'fits in uint64')
    if case == 'negative_step':
        assert 'larger than' not in message
    if case == 'positive_step':
        assert 'could be negative' not in message
