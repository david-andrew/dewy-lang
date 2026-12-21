"""facts_ranges, facts_pushes: a counter stepped at most once a pass keeps behind a range index from any constant start.

In `loop i in [c..n)` a local stepped by +0/+1 from a constant entry `e` is at most `e + (i - c)` at the top
of each pass, as it was for `c = 0`; so `j` from 0 under `i` from 1 stays below `i`, and `out[j]` after
`j += 1` is in bounds.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


COUNTER = (Path(__file__).parent / 'cases/domainsweep14/range_counter.dewy').read_text()
INDEX = 'out[j]'


@pytest.mark.parametrize('write', WRITES)
def test_stale_j(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(COUNTER, 'j', 'int', '(-1)', write), INDEX)


@pytest.mark.parametrize('old,new', [
    # a step of two, or two steps a pass
    ('            j += 1\n', '            j += 2\n'),
    ('            out[j] = x\n', '            out[j] = x\n            j += 1\n'),
    # the range starting at 0, or the counter at 1: no pass behind
    ('[1..out.length)', '[0..out.length)'),
    ('    let j = 0\n', '    let j = 1\n'),
    # a start that is not a constant
    ('[1..out.length)', '[out.length // 2..out.length)'),
])
def test_range_counter_rejected(compiler, tmp_path, old, new):
    assert old in COUNTER
    rejected(compiler, tmp_path, COUNTER.replace(old, new, 1), INDEX)
