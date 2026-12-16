"""facts_slice_prep and facts_loops must check the cursor on every incoming edge."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('write', [
    'source = []', 'source.clear()', 'empty(@source)', 'later(pos @source)',
    'let f = @empty; f(@source)',
    'let f = ($capture @source) => { source.clear() }; f()',
    'defer empty(@source)',
    'let copy = source; copy.clear(); source = copy',
    'let other:array<string> = []; [source other] = [other source]',
    'loop @v in source { v = "" }; source.clear()',
    'source.clear(); source.extend(source)',
    'pos += 1', 'advance(@pos)', 'pos = -1', 'if row =? "" { pos += 1; continue }',
    'if row =? "" { source.clear(); break }',
    'global', 'inclusive', 'empty', 'unchecked',
])
def test_slice_cursor(compiler, tmp_path, write):
    init, start = 'let source = xs', 0
    check = 'if source.get(pos) not=? row return'
    if write == 'global':
        init, write = 'source = xs', 'mutate()'
    elif write == 'inclusive':
        check, write = 'if pos >? source.length return', ''
    elif write == 'empty':
        start, write = 1, ''
    elif write == 'unchecked':
        check, write = '', ''
    path = tmp_path / 'tail.dewy'
    path.write_text(f'''
let source:array<string> = []
mutate = ():>void => {{ source.clear() }}
empty = (@a:array<string>):>void => {{ a.clear() }}
later = (_:int @a:array<string>):>void => {{ empty(@a) }}
advance = (@p:int):>void => {{ p += 1 }}
tail = (xs:array<string> patch:array<string>):>void => {{
    {init}
    let pos:int = {start}
    loop row in patch {{
        {check}
        pos += 1
        {write}
    }}
    printl(source[pos..])
}}
tail(["x"] ["x"])
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'cannot prove slice' in text and 'source[' in text, text
