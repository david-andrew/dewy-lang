"""Reject a worklist proof after any path can introduce an out-of-grid cell."""
import subprocess

import pytest

from tests.support import case_source, compiler  # noqa: F401


@pytest.mark.parametrize('change', [
    'poison(@stack)',
    'let add = ($capture @stack):>void => { stack.push(Cell["bad" (-1)]) }; add()',
    'let fn = @poison; fn(@stack)',
    'let spare = [Cell["bad" (-1)]]; [stack spare] = [spare stack]',
    'defer { stack.push(Cell["bad" (-1)]) }',
    'stack.push(Cell["good" 0]); loop @cell in stack { cell.col = -1 }',
    'let saved = stack; stack = saved; stack.push(Cell["bad" (-1)])',
    'stack.push(Cell["bad" (-1)]); stack.extend(stack)',
    'late(stack.length @stack)',
    'stack.extend(from_global())',
    'stack.extend([loop d in dirs if 0 <=? d <=? grid.length Cell["edge" d]])',
    'grid.clear()',
])
def test_reject_coordinate_write(compiler, tmp_path, change):
    source = case_source('coordinate_stack/extend')
    helpers = """
poison = (@xs:array<Cell>):>void => { xs.push(Cell["bad" (-1)]) }
late = (_n:int @xs:array<Cell>):>void => { poison(@xs) }
let cells:array<Cell> = []
from_global = ():>array<Cell> => { cells.push(Cell["bad" (-1)]); cells }
"""
    source = source.replace('walk = ', helpers + '\nwalk = ')
    source = source.replace('            stack.extend', '            ' + change + '\n            stack.extend', 1)
    program = tmp_path / 'write.dewy'
    program.write_text(source)
    checked = subprocess.run([compiler, 'check', program], capture_output=True, text=True)
    assert checked.returncode and 'cannot prove index is in bounds' in checked.stderr, checked.stderr
