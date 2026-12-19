"""facts_compare, facts_capture, facts_forgets and refine_siblings: a ring buffer's declared field contracts.

`not=?` beside a known order narrows both intervals as `<?` does (facts_compare); a push or a call
that grew a length by d leaves the old length d below the largest one (facts_capture, facts_forgets);
swap, reverse and sort of a field that others bound only by its length work in place (refine_siblings).
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


RING = (Path(__file__).parent / 'cases/provergaps28/ring_fields.dewy').read_text()
ROOM = (Path(__file__).parent / 'cases/provergaps28/grown_room.dewy').read_text()
FITS = 'cannot prove refinement `'


@pytest.mark.parametrize('write', WRITES)
def test_stale_n(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(ROOM, 'n', 'addr', '281474976710655', write), ': error: ')


@pytest.mark.parametrize('old,new,error', [
    # no growth before len grows
    ('        if len =? buf.length {buf.push(0)}\n', '', 'len + 1'),
    # a disequality with no order known
    ('        if len not=? buf.length {', '        if len not=? head {', 'len + 1'),
    # shrinking the field others are bounded by
    ('        buf.sort()\n', '        if buf.length >? 1 {buf.pop;}\n', 'head <? buf.length'),
])
def test_ring_rejected(compiler, tmp_path, old, new, error):
    assert old in RING
    rejected(compiler, tmp_path, RING.replace(old, new, 1), error)


@pytest.mark.parametrize('old,new,error', [
    # the callee may not grow the array
    ('add_one = (@xs:array<int64>):>void => {xs.push(0)}', 'add_one = (@xs:array<int64>):>void => {if xs.length >? 5 {xs.push(0)}}', 'n + 1'),
    # nor the record's field
    ('add_item = (@b:Bag):>void => {b.items.push(0)}', 'add_item = (@b:Bag):>void => {b.items.push(0); b.items.pop;}', 'k + 1'),
    # a permutation keeps the length
    ('    ys.push(1)\n', '    ys.reverse()\n', 'c + 1'),
    # an order that allows equality past the disequality
    ('    if n <=? m {', '    if n <=? m + 1 {', 'n + 1'),
])
def test_room_rejected(compiler, tmp_path, old, new, error):
    assert old in ROOM
    rejected(compiler, tmp_path, ROOM.replace(old, new, 1), error)
