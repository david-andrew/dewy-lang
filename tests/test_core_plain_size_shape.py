"""nd_contract_ops: a module binding named as a matrix dimension is held by the shape's contract.

`let grid:array<bool length=[SIZE SIZE]>`, with `SIZE = 8` a plain module binding, sizes the
matrix by SIZE's value, as a const does, so the shape survives an `@` call. That holds only while
nothing changes SIZE: every write to it, anywhere in the program, is an error naming the contract.
"""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


def program(write, before=''):
    return f'''SIZE = 8
{before}main = () => {{
    let grid:array<bool length=[SIZE SIZE]> = zeros<bool>(SIZE SIZE)
    {write}
    printl(grid[SIZE - 1 SIZE - 1])
}}
'''


CHANGED = "'SIZE' is changed here, but a contract names it"


@pytest.mark.parametrize('write,before', [
    ('SIZE = 9', ''),
    ('SIZE += 1', ''),
    ('grow()', 'grow = ():>void => { SIZE = 9 }\n'),
    ('bump(@SIZE)', 'bump = (@n:int):>void => { n += 1 }\n'),
    ('let f = () => { SIZE = 9 }; f()', ''),
    ('defer SIZE = 9', ''),
    ('let other = 9; [SIZE other] = [other SIZE]', ''),
    ('let r = @SIZE; r = 9', ''),
])
def test_written_dimension_rejected(compiler, tmp_path, write, before):
    rejected(compiler, tmp_path, program(write, before), CHANGED)


def test_written_at_top_level_or_later_rejected(compiler, tmp_path):
    rejected(compiler, tmp_path, program('let k = 0', 'SIZE = 9\n'), CHANGED)
    rejected(compiler, tmp_path, program('grow()') + 'grow = ():>void => { SIZE = 9 }\n', CHANGED)
