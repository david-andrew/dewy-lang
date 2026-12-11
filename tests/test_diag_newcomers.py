"""Newcomer repairs from coerce_expression, witness_ops, dewy_grammar,
checks_assign_hooks and checks_stmt_hooks are visible at the failing expression.
"""

import pytest

from tests.support import ROOT
from tests.test_diag_precond_escape import assert_case_hover


@pytest.mark.parametrize(('case', 'headline'), [
    ('array_element_type', 'type mismatch'),
    ('whole_count', 'cannot prove'),
    ('inequality', 'expected an expression'),
    ('text_append', 'does not add text'),
    ('cancellation', 'passes `Canceled`'),
])
def test_newcomer_hover(tmp_path, case, headline):
    original = ROOT / 'tests/cases/diag_newcomers' / f'{case}.dewy'
    assert_case_hover(tmp_path, original, headline)
