"""facts_forgets must distinguish recursive cell updates from writes to a row."""
from pathlib import Path
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps18/memo.dewy').read_text()
HELPERS = '''shorten = (@xs:array<int>) => xs.clear()
later = (_old:array<int> @xs:array<int>) => xs.clear()
'''


@pytest.mark.parametrize('write', [
    'grid[i] = []', 'grid[i].clear()', 'grid[i].pop()', 'grid = [[]]',
    'let ref = @grid[i]; ref.clear()', 'shorten(@grid[i])',
    'let f = @shorten; f(@grid[i])', 'defer shorten(@grid[i])',
    'later(grid[i] @grid[i])', 'loop @row in grid { row.clear() }',
    'let other = grid; other[i] = []; grid = other',
    'grid.extend(grid); grid[i] = []', 'let empty:array<array<int>> = []; [grid empty] = [empty grid]',
])
def test_changed_matrix(compiler, tmp_path, write):
    src = SOURCE.replace('grid[i][j] = 1', 'grid[i][j] = 1; ' + write + '; return 0')
    rejected(compiler, tmp_path, HELPERS + src, 'grid[i][j]')


@pytest.mark.parametrize('write', WRITES)
def test_changed_after_call(compiler, tmp_path, write):
    src = SOURCE.split('let table =')[0].replace('# write', '') + '''use = (input:Table) => {
    let t = input
    if t.grid.is_empty or t.grid[0].length <=? 1 return
    t.write(0 0);
    # write
    printl(t.grid[0][1])
}
use(Table[grid=[[9 8]]])
'''
    rejected(compiler, tmp_path, mutation(src, 't', 'Table', 'Table[grid=[[]]]', write), 't.grid[0][1]')


def test_cell_value_not_preserved(compiler, tmp_path):
    src = SOURCE.replace('grid[i][j] = 1', 'grid[i][1] = -1').replace(
        'if j =? 0', 'if grid[i].length <? 2 return 0\n        if j =? 0').replace(
        'else { grid[i][j] = write(i j-1) + 1 }',
        '''else {
            if grid[i][1] <? 0 or grid[i][1] >=? grid[i].length return 0
            write(i 0);
            return grid[i][grid[i][1]]
        }''')
    rejected(compiler, tmp_path, src, 'grid[i][grid[i][1]]')


def test_bad_bound(compiler, tmp_path):
    rejected(compiler, tmp_path, SOURCE.replace('j >=?', 'j >?'), 'grid[i][j]')
