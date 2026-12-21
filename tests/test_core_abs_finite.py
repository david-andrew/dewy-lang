"""float_ops: `abs(x) <? c` bounds x within c of zero, so a finite c makes x a finite number.

A comparison that bounds a library `abs` of a float from above (`<?`, `<=?`, either side) bounds its
argument on both sides and, when it holds, rules out NaN, as `-c <? x <? c` would; `int(x)` then needs
no `is_finite` test.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


ABS = (Path(__file__).parent / 'cases/domainsweep14/abs_finite.dewy').read_text()
CONVERT = 'cannot prove `x` fits in int'
GUARD = 'abs(x) <? 1e21'


@pytest.mark.parametrize('write', WRITES)
def test_stale_x(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(ABS, 'x', 'float64', 'float64.inf', write), CONVERT)


@pytest.mark.parametrize('new', [
    # bounded from below, or not bounded
    'abs(x) >? 1e21',
    'abs(x) >=? 0.0',
    'abs(x) not=? 1e21',
    # an infinite or unknown limit
    'abs(x) <? float64.inf',
    'abs(x) <? v',
    # not the library's abs
    'x <? 1e21',
    'same(x) <? 1e21',
])
def test_abs_bound_rejected(compiler, tmp_path, new):
    assert GUARD in ABS
    source = 'same = (a:float64):>float64 => a\n' + ABS.replace(GUARD, new, 1)
    rejected(compiler, tmp_path, source, CONVERT)


def test_abs_either_branch_rejected(compiler, tmp_path):
    old = '    if abs(x) <? 1e21 and x =? floor(x) {\n'
    assert old in ABS
    rejected(compiler, tmp_path, ABS.replace(old, '    if not (abs(x) <? 1e21 and x =? floor(x)) {\n', 1), CONVERT)
    rejected(compiler, tmp_path, ABS.replace(old, '    if abs(x) <? 1e21 or x =? floor(x) {\n', 1), CONVERT)
