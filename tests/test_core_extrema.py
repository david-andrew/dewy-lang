"""facts_library and facts_capture attach minima to the exact array.
facts_values and facts_elements use them on reads. facts_routes drops
them on replacement. facts_compare cancels a shared exact offset.
"""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


BUCKET = '''tally = (items:array<int>) => {
    let xs = items
    if xs.is_empty return
    let low = min(xs)
    let bins = fill(0 max(xs) + 1 - low)
    # write
    loop value in xs { bins[value - low] += 1 }
    printl(bins)
}
tally([2 4])
'''
WIDTH = '''show = (items:array<array<int>>) => {
    let grid = items
    if grid.is_empty return
    let width = grid[0].length
    loop row in grid { width = min(width row.length) }
    # write
    loop i in [0..width) { loop row in grid { printl(row[i]) } }
}
show([[1] [2 3]])
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('src,key,ty,bad', [
    (BUCKET, 'xs', 'array<int>', '[0]'), (BUCKET, 'low', 'int', '3'),
    (BUCKET, 'bins', 'array<int>', '[0]'),
    (WIDTH, 'grid', 'array<array<int>>', '[[1] []]'), (WIDTH, 'width', 'int64', '3'),
], ids=['source','offset','bins','rows','width'])
def test_stale_extrema(compiler, tmp_path, write, src, key, ty, bad):
    rejected(compiler, tmp_path, mutation(src, key, ty, bad, write),
             'bins[value - low]' if src == BUCKET else 'row[i]')


@pytest.mark.parametrize('old,new', [
    ('max(xs) + 1', 'max(xs)'), ('max(xs) + 1 - low', 'max(xs) + 1 - 3'),
    ('max(xs) + 1 - low', 'max(xs) + 1 - (low+1)'),
    ('value - low', 'value - low + 1'), ('value - low', 'value - low - 1'),
    ('min(xs)', 'max(xs)'), ('min(xs)', 'min([3])'), ('max(xs)', 'max([2])'),
    ('# write', 'xs[0] = 1'), ('# write', 'xs[0] = 9'), ('# write', 'xs.push(0)'),
    ('# write', 'xs.extend([0])'), ('# write', 'loop @e in xs { e = 1 }'),
    ('# write', 'let copy = xs; copy[0] = 0; xs = copy'),
    ('loop value in xs', 'loop value in [0]'),
])
def test_shifted_bucket(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, BUCKET.replace(old, new), 'index is')


@pytest.mark.parametrize('old,new', [
    ('min(', 'max('), ('row.length)', 'row.length+1)'),
    ('min(width row.length)', 'row.length'), ('[0..width)', '[0..width]'),
    ('loop row in grid { width', 'loop row in grid { if row.is_empty continue; width'),
    ('loop row in grid { width', 'loop row in grid { if row.is_empty break; width'),
    ('loop row in grid { width', 'loop row in grid[..1) { width'),
    ('# write', 'grid[0] = []'), ('# write', 'grid[0].clear()'),
    ('# write', 'grid.push([])'), ('# write', 'grid.extend([[]])'),
    ('# write', 'loop @r in grid { r.clear() }'),
    ('# write', 'let copy = grid; copy[0] = []; grid = copy'),
    ('# write', 'grid[0] = []; width += 1'),
])
def test_short_row(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, WIDTH.replace(old, new), 'row[i]')
