"""effect_scan, effect_graph, effect_costs, effect_classifiers: a callee's writes to its own arrays.

Inside `bump(@grid:Grid)`, a call `count(grid 0 0)` to a callee that copies its value parameter,
builds its own n-d array, or writes into either keeps `grid`'s shape: the n-d index store's
failure helpers (`__index_panic`, which never returns) write nothing of the caller's, a shape
literal `[a b]` converted to an array is a fresh allocation, and so is `grid.copy`. A callee that
also writes a global (which `grid` may alias), by any route, still forgets, and `grid[0 0]`
after the call is unproven.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience


def program(before='', body='', params='', args=''):
    return f'''const SIZE = 4
Grid:type = (array<int length=[SIZE SIZE]>)
let G = zeros<int>(SIZE SIZE)
{before}
count = (grid:Grid r:int64 c:int64{params}):>int => {{
    {body}
}}
bump = (@grid:Grid):>int => {{
    let e = [[1 2]]
    let k = count(grid 0 0{args})
    grid[0 0] = e.length
    k
}}
main = () => {{
    let grid:Grid = fill(0 SIZE SIZE)
    let m = bump(@grid)
    printl(grid[SIZE - 1 SIZE - 1] + m)
}}
'''


OWN = {
    'copy_then_write': ('let mine = grid\n    mine[0 0] = 5\n    mine[0 0]', '5'),
    'copy_then_row_write': ('let mine = grid\n    mine[0][0] = 5\n    mine[0 0]', '5'),
    'explicit_copy_then_write': ('let mine = grid.copy\n    mine[0 0] = 5\n    mine[0 0]', '5'),
    'parameter_write': ('grid[0 0] = 5\n    grid[0 0]', '5'),
    'fresh_array_write': ('let mine = zeros<int>(2 2)\n    mine[0 0] = 5\n    mine[0 0]', '5'),
    'fresh_array_read': ('let mine = zeros<int>(2 2)\n    mine[0 0]', '0'),
}

SHRINK = 'G = zeros<int>(1 1)'
UNPROVEN = 'cannot prove index is in bounds: `grid[0 0]`'
OWN_WRITE = 'let mine = grid\n    mine[0 0] = 5\n    '

WRITES = {
    'direct': dict(body=f'{OWN_WRITE}{SHRINK}\n    mine[0 0]'),
    'nested': dict(before=f'shrink = ():>void => {{ {SHRINK} }}', body=f'{OWN_WRITE}shrink()\n    mine[0 0]'),
    'fresh_then_global': dict(body=f'let mine = zeros<int>(2 2)\n    mine[0 0] = 5\n    {SHRINK}\n    mine[0 0]'),
    'copy_then_global': dict(body=f'let mine = grid.copy\n    mine[0 0] = 5\n    {SHRINK}\n    mine[0 0]'),
    'never_returning': dict(before=f'die = ():>never => {{ {SHRINK}; exit(3) }}',
                            body=f'{OWN_WRITE}if r >? 9 {{ die() }}\n    mine[0 0]'),
    'callback': dict(params=' cb:(():>void)', body=f'{OWN_WRITE}cb()\n    mine[0 0]', args=f' () => {{ {SHRINK} }}'),
    'lend': dict(before='shrink = (@m:array<int length=[_ _]>):>void => { m = zeros<int>(1 1) }',
                 body=f'{OWN_WRITE}shrink(@G)\n    mine[0 0]'),
}


@pytest.mark.parametrize('name', sorted(OWN))
def test_own_writes_keep_shape(compiler, tmp_path, name):
    body, out = OWN[name]
    path = tmp_path / 'main.dewy'
    path.write_text(program(body=body))
    run = subprocess.run([compiler, 'run', path], capture_output=True, text=True, timeout=patience(60))
    assert run.returncode == 0, run.stderr + run.stdout
    assert run.stdout.strip().splitlines()[-1] == out


@pytest.mark.parametrize('name', sorted(WRITES))
def test_reaching_callee_forgets(compiler, tmp_path, name):
    rejected(compiler, tmp_path, program(**WRITES[name]), UNPROVEN)
