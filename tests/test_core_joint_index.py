"""facts_slice_prep, facts_joins, facts_conditions, facts_capture and proof_ops
track sums of exact snapshots only while both incoming paths justify them.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps21/sums.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject', ['start', 'size'])
def test_stale_sum(compiler, tmp_path, write, subject):
    src = mutation(SOURCE, subject, 'int', '-100', write)
    rejected(compiler, tmp_path, src, 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('let start = 0', 'let start = -1'),
    ('i-k+1 k', 'i-k-1 k'),
    ('i-k+1 k', 'i-k+1 k-2'),
    ('# write', 'if i =? 0 { size = -100; continue }'),
    ('# write', 'if i =? 0 { start = -100; break }'),
    ('start-1 size+1', 'start-3 size+1'),
    ('size += 1', 'size -= 1'),
    ('size <? xs.length', 'size <=? xs.length'),
    ('xs[start+size]', 'xs[start+size-2]'),
])
def test_joint_index_requires_induction(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'in bounds')
