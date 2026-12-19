"""facts_callback_lengths: a callback call keeps its caller's `@` array lengths only when no call site lets the callback reach them."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps27/callback_lengths.dewy').read_text()
SORTED = 'cannot prove index is in bounds: `'


@pytest.mark.parametrize('write', WRITES)
def test_stale_xs(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'xs', 'array<int64>', '[]', write), 'xs[0]')


@pytest.mark.parametrize('old,new', [
    # a closure sharing the array it is passed beside, popping it
    ('order(@ys (a b) => b - a)', 'order(@ys ($capture @ys a b) => {\n        if ys.length >? 0 {ys.pop;}\n        b - a\n    })'),
    # the same through a call in a loop's condition
    ('insertion(@ws @compare_ints)', 'insertion(@ws ($capture @ws a b) => {\n        if ws.length >? 1 {ws.pop;}\n        a - b\n    })'),
    # a callback popping the global passed beside it
    ('order(@zs @shrink_others)', 'order(@others @shrink_others)'),
    # the same through a caller's own `@` parameter
    ('main = () => {', 'wrap = (@w:array<int64>):>void => order(@w @shrink_others)\nmain = () => {\n    wrap(@others)'),
    # a field of a record a closure shares
    ('main = () => {', 'Box:type = [items:array<int64>]\nmain = () => {\n    let box = Box[[2 1]]\n    order(@box.items ($capture @box a b) => {\n        if box.items.length >? 0 {box.items.pop;}\n        a - b\n    })'),
    # a callback lent the array itself
    ('compare_ints = (a:int64 b:int64):>int => a - b',
     'compare_ints = (a:int64 b:int64):>int => a - b\nlend = (@x:array<int64> cut:((@v:array<int64>):>void)):>int64 => {\n    if x.length >? 0 {\n        cut(@x)\n        return x[0]\n    }\n    0\n}'),
])
def test_rejected(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), SORTED if 'cut(@x)' not in new else 'return x[0]')
