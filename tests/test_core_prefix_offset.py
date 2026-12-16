"""facts_compare and facts_capture relate only the selected value to the tested text."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('write', [
    'line = ""', 'clear(@line)', 'later(level @line)',
    'let f = @clear; f(@line)',
    'let f = ($capture @line) => { line = "" }; f()',
    'if level >? 0 { defer clear(@line) }',
    'let copy = line; clear(@copy); line = copy',
    'let other = ""; [line other] = [other line]',
    'let xs = [line]; loop @v in xs { v = "" }; line = xs[0]',
    'let xs = [""]; xs.extend(xs); line = xs[0]',
    'level += 1', 'level = -3',
    'global', 'inclusive', 'short', 'other', 'empty', 'between', 'larger',
])
def test_prefix_offset(compiler, tmp_path, write):
    init, before, offset, long = 'let line = text', '', 'level+1', 2
    first, second = 'line.startswith("# ")', 'line.startswith("## ")'
    if write == 'global':
        init, write = 'line = text', 'mutate()'
    elif write == 'inclusive':
        offset, write = 'level+2', ''
    elif write == 'short':
        first, write = 'line.startswith("#")', ''
    elif write == 'empty':
        first, write = 'line.startswith("")', ''
    elif write == 'other':
        first, write = 'other.startswith("# ")', ''
    elif write == 'between':
        before, write = 'clear(@line)', ''
    elif write == 'larger':
        long, write = 3, ''
    path = tmp_path / 'heading.dewy'
    path.write_text(f'''
let line = ""
mutate = ():>void => {{ line = "" }}
clear = (@s:string):>void => {{ s = "" }}
later = (_:int @s:string):>void => {{ clear(@s) }}
render = (text:string other:string):>void => {{
    {init}
    let heading = {first} or {second}
    {before}
    if heading {{
        let level:int = if {second} {long} else 1
        {write}
        printl(line[{offset}..])
    }}
}}
render("# " "# ")
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'slice' in text and 'line[' in text, text
