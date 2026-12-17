"""facts_forgets carries only row lengths through recursive cell writes."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


TOUCH = '''touch = (@grid:array<array<int>> i:int j:int):>void => {
    if i <? 0 or i >=? grid.length or j <? 0 or j >=? grid[i].length return
    if j >? 0 { touch(@grid i j-1) }
    grid[i][j] = 1
    # write
}
let grid = [[2 3]]
touch(@grid 0 1)
printl(grid)
'''
USE = 'grid[i][j]'


@pytest.mark.parametrize('write', [
    'grid[i] = []', 'grid[i].clear()', 'grid[i].pop();', 'grid = [[]]',
    'let ref = @grid[i]; ref.clear()', 'shrink(@grid[i])',
    'let f = @shrink; f(@grid[i])', 'defer shrink(@grid[i])',
    'late(grid[i] @grid[i])', 'loop @row in grid { row.clear() }',
    'let other = grid; other[i] = []; grid = other',
    'grid.extend(grid); grid[i] = []', 'let empty:array<array<int>> = []; [grid empty] = [empty grid]',
])
def test_changed_row(compiler, tmp_path, write):
    intro = '''shrink = (@row:array<int>) => row.clear()
late = (_old:array<int> @row:array<int>) => row.clear()
'''
    rejected(compiler, tmp_path, intro + TOUCH.replace('# write', write), USE)


@pytest.mark.parametrize('write', WRITES)
def test_changed_after_recursion(compiler, tmp_path, write):
    src = TOUCH.split('let grid =')[0].replace('# write', '') + '''use = (input:array<array<int>>) => {
    let matrix = input
    if matrix.is_empty or matrix[0].length <=? 1 return
    touch(@matrix 0 0)
    # write
    printl(matrix[0][1])
}
use([[9 8]])
'''
    rejected(compiler, tmp_path, mutation(src, 'matrix', 'array<array<int>>', '[[42]]', write), 'matrix[0]')


def test_cell_is_fresh(compiler, tmp_path):
    src = TOUCH.replace('j:int)', 'j:int again:bool)').replace('@grid 0 1)', '@grid 0 1 true)')
    src = src.replace('if j >? 0 { touch(@grid i j-1) }', """if not again { grid[i][j] = -1; return }
    if grid[i][j] <? 0 or grid[i][j] >=? grid[i].length return
    touch(@grid i j false)""").replace('grid[i][j] = 1', 'grid[i][grid[i][j]] = 1')
    rejected(compiler, tmp_path, src, 'grid[i][grid[i][j]]')


def test_one_past_row(compiler, tmp_path):
    rejected(compiler, tmp_path, TOUCH.replace('j >=?', 'j >?'), USE)
