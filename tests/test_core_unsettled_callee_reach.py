"""facts_forgets: a call a return summary's run has not settled forgets only what it can reach.

Inside `bump(@grid:Grid)`, with a nested-array local that binds exposed values, a call
`count(grid 0 0)` given only plain values, to a program function that writes no place of the
program's, keeps `grid`'s shape. A callee that may write a global (which `grid` may alias), by
any route, still forgets every exposed value, and `grid[0 0]` after the call is unproven.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience


def program(before='', params='', body='', args=''):
    return f'''const SIZE = 4
Grid:type = (array<int length=[SIZE SIZE]>)
let G = zeros<int>(SIZE SIZE)
{before}
count = (grid:Grid r:int64 c:int64{params}):>int => {{
    {body}
    grid[0 0]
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


SHRINK = 'G = zeros<int>(1 1)'
UNPROVEN = 'cannot prove index is in bounds: `grid[0 0]`'

WRITES = {
    'direct': dict(body=SHRINK),
    'nested': dict(before=f'shrink = ():>void => {{ {SHRINK} }}', body='shrink()'),
    'self_recursive': dict(body=f'if r >? 0 {{ return count(grid r - 1 c) }}\n    {SHRINK}'),
    'recursive_helper': dict(before=f'shrink = (n:int):>void => {{ if n >? 0 {{ shrink(n - 1) }} else {{ {SHRINK} }} }}',
                             body='shrink(2)'),
    'mutual_recursion': dict(before=f'''ping = (n:int):>void => {{ if n >? 0 {{ pong(n - 1) }} }}
pong = (n:int):>void => {{ {SHRINK}; ping(n) }}''', body='ping(2)'),
    'lambda': dict(body=f'let f = () => {{ {SHRINK} }}\n    f()'),
    'function_value': dict(before=f'let hook = () => {{ {SHRINK} }}', body='hook()'),
    'callback': dict(params=' cb:(():>void)', body='cb()', args=f' () => {{ {SHRINK} }}'),
    'record_callable': dict(before='Hooks:type = [run:(():>void)]', params=' h:Hooks', body='h.run()',
                            args=f' Hooks[() => {{ {SHRINK} }}]'),
    'lend': dict(before='shrink = (@m:array<int length=[_ _]>):>void => { m = zeros<int>(1 1) }', body='shrink(@G)'),
}


@pytest.mark.parametrize('name', sorted(WRITES))
def test_reaching_callee_forgets(compiler, tmp_path, name):
    rejected(compiler, tmp_path, program(**WRITES[name]), UNPROVEN)


def test_reading_callee_keeps_shape(compiler, tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(program(body='if G.length.length >? 9 { return 0 }'))
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stderr + run.stdout
