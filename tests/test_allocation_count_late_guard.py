"""nd_contract_ops relates the allocated length to the evaluated count."""

import re
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401


WRITES = {
    'borrow': ('', 'let held = @count\nheld = 2'),
    'private_capture': ('', 'let change = ($capture count):>int => { count = 2; count }\ncount = change()'),
    'shared_capture': ('', 'let change = ($capture @count):>void => { count = 2 }\nchange()'),
    'function_value': (
        'set_two = (@n:int):>void => { n = 2 }',
        'let change:<(@n:int):>void> = @set_two\nchange(@count)',
    ),
    'unpack': ('', 'let other = 0\n[count other] = [2 1]'),
    'callee': ('set_two = (@n:int):>void => { n = 2 }', 'set_two(@count)'),
    'defer': ('', 'if true { defer count = 2 }'),
    'copy_between_writes': ('', 'row.push(1)\nlet previous = row\nrow = previous[0..0)\ncount = 2'),
    'self_extend': ('', 'row.clear()\nrow.extend(row)\ncount = 2'),
    'later_argument': (
        'clear = (ignored:int64 @values:array<int64>):>void => values.clear()',
        'clear(0 @row)\ncount = 2',
    ),
}

PROGRAMS = {
    'place_loop': '''
read = (width:int):>int64 => {
    let rows = [fill(int64(7) width)]
    loop @row in rows { row.clear() }
    if width <=? 1 return 0
    return rows[0][1]
}
main = () => printl(read(2))
''',
    'global_call': '''
let count:int = 0
quiet = ():>int64 => { count = 2; 0 }
read = ():>int64 => {
    let row = fill(int64(7) count)
    let ignored = quiet()
    if count <=? 1 return 0
    return row[1]
}
main = () => printl(read())
''',
    'empty_array': '''
read = (width:int):>int64 => {
    let row = fill(int64(7) width)
    if width =? 0 return row[0]
    return 0
}
main = () => printl(read(0))
''',
    'inclusive_end': '''
read = (width:int):>int64 => {
    let row = fill(int64(7) width)
    if width <=? 1 return 0
    loop i in [0..width] { printl(row[i]) }
    return 0
}
main = () => printl(read(2))
''',
}


@pytest.mark.parametrize('name', [*WRITES, *PROGRAMS])
def test_original_fill_count_cannot_justify_an_invalid_read(compiler, tmp_path, name):
    if name in WRITES:
        preamble, mutation = WRITES[name]
        source = f'''{preamble}
read = (width:int):>int64 => {{
    let count = width
    let row = fill(int64(7) count)
{indent(mutation, '    ')}
    if count <=? 1 return 0
    return row[1]
}}
main = () => printl(read(0))
'''
    else:
        source = PROGRAMS[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(20))
    assert result.returncode != 0, result.stdout
    assert re.search(r'error: .*index is (?:not )?in bounds', result.stderr), result.stderr
    assert 'return row' in result.stderr or 'printl(row[i])' in result.stderr, result.stderr
