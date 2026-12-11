"""Queue and predecessor facts require monotone keys and verified writes on every path."""
import subprocess

import pytest

from tests.support import case_source, compiler  # noqa: F401


@pytest.mark.parametrize('write', [
    'parent[next] = "missing"',
    'queue.push("missing")',
    'erase(@parent)',
    'let erase_it = @erase; erase_it(@parent)',
    'let change = ($capture @parent):>void => { parent.clear() }; change()',
    'let spare:dict<string string> = []; [parent spare] = [spare parent]',
    'defer { parent[next] = "missing" }',
    'loop @key in queue { key = "missing" }',
    'let old = parent; parent[next] = "missing"; let saved = old',
    'queue.push("missing"); queue.extend(queue)',
    'late(next @parent)',
    'parent[next] = from_global()',
])
def test_reject_predecessor_write(compiler, tmp_path, write):
    source = case_source('predecessor_keys/ladder')
    helpers = """
erase = (@table:dict<string string>):>void => { table.clear() }
late = (_key:string @table:dict<string string>):>void => { erase(@table) }
let previous = "good"
from_global = ():>string => { previous = "missing"; previous }
"""
    source = source.replace('ladder = ', helpers + '\nladder = ')
    source = source.replace('                queue.push(next)', '                queue.push(next)\n                ' + write)
    program = tmp_path / 'bad_predecessor.dewy'
    program.write_text(source)
    checked = subprocess.run([compiler, 'check', program], capture_output=True, text=True)
    assert checked.returncode and 'cannot prove the key is in the dictionary' in checked.stderr, checked.stderr
