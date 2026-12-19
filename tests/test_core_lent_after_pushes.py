"""facts_pushes: an array built by a push loop keeps its length across a later `@` lend that cannot shrink it."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps27/lent_after_pushes.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_xs(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'xs', 'array<int64>', '[]', write), 'xs[')


@pytest.mark.parametrize('old,new', [
    # the lent callee shrinks the array
    ('        x[1] = t\n', '        x[1] = t\n        x.pop;\n'),
    # a lend inside the loop body to a callee that shrinks it
    ('{xs.push(i % 7)}', '{xs.push(i % 7); cut(@xs)}'),
    # a lasting reference written in the loop body
    ('{xs.push(i % 7)}', '{\n        xs.push(i % 7)\n        let p = @xs; p = []\n    }'),
    # a closure sharing the array, called after the loop
    ('    loop i in', '    let drop = ($capture @xs) => {if xs.length >? 0 {xs.pop;}}\n    loop i in'),
])
def test_rejected(compiler, tmp_path, old, new):
    assert old in SOURCE
    source = SOURCE.replace(old, new, 1)
    if 'cut(@xs)' in new:
        source = source.replace('main = () => {', 'cut = (@x:array<int64>):>void => {if x.length >? 0 {x.pop;}}\nmain = () => {', 1)
    if 'drop =' in new:
        source = source.replace('    first_two(@xs)\n', '    first_two(@xs)\n    drop()\n', 1)
    rejected(compiler, tmp_path, source, 'xs[')
