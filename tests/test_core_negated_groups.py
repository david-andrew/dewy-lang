"""A refuted `a and (x1 or x2)` refutes `a and x1` for each pure leaf, beside an impure one."""
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps25/negated_else_if.dewy').read_text()


@pytest.mark.parametrize('old,new', [
    ('(r+1 =? n or p[r+1] =? 47)', '(r+2 =? n or p[r+1] =? 47)'),
    ('(r+1 =? n or p[r+1] =? 47)', '(r+1 >? n or p[r+1] =? 47)'),
    ('} else if p[r] =? 46 and p[r+1]', '} else if p[r] =? 45 and p[r+1]'),
    ('} else if p[r] =? 46 and p[r+1] =? 46 {', '}\n        if r <? n and p[r] =? 46 and p[r+1] =? 46 {'),
])
def test_bad_group(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'p[r + 1]')
