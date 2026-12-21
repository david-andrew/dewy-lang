"""facts_numeric: a left shift by a constant count is the product by its power of two.

`pos << 1` gets the product transfer `pos * 2` has (its relations to what bounds pos), within the
interval the shift itself allows, so `(pos << 1) + 1` under `pos <? n >> 1` indexes an array of n.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SHIFT = (Path(__file__).parent / 'cases/domainsweep14/shift_index.dewy').read_text()
INDEX = 'data[left]'


@pytest.mark.parametrize('write', WRITES)
def test_stale_pos(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SHIFT, 'pos', 'int64', '9', write), INDEX)


@pytest.mark.parametrize('old,new', [
    # a larger factor, or a larger offset
    ('(pos << 1) + 1', '(pos << 2) + 1'),
    ('(pos << 1) + 1', '(pos << 1) + 2'),
    # a count that is not a constant
    ('(pos << 1) + 1', '(pos << _k) + 1'),
    # the bound one wider
    ('pos <? n >> 1', 'pos <=? n >> 1'),
    # no lower bound
    ('0 <=? pos and ', ''),
])
def test_shift_rejected(compiler, tmp_path, old, new):
    assert old in SHIFT
    rejected(compiler, tmp_path, SHIFT.replace(old, new, 1), INDEX)
