"""Optional unions narrowed by match arms, tests and writes, and conversions by a type's other name
(tests/cases/optional_union_match, tests/cases/alias_conversion), also in a debug build (-g), which
the golden cases leave out.

The code is in checker_match, checker_narrow_writes, checker_type_tests, checks_assign_hooks,
checks_istype, expr_hints, path_narrowing and unresolved_call_names."""
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_codegen_answers import test_debug_build as check_debug_build

ROOT = Path(__file__).parent / 'cases'
CASES = sorted(out.with_suffix('.dewy') for name in ('optional_union_match', 'alias_conversion')
               for out in (ROOT / name).glob('*.out'))


@pytest.mark.parametrize('case', CASES, ids=lambda p: p.stem)
def test_debug_answers(compiler, tmp_path, case):  # noqa: F811
    check_debug_build(compiler, tmp_path, case)


def test_cases_found():
    assert {case.parent.name for case in CASES} == {'optional_union_match', 'alias_conversion'}
