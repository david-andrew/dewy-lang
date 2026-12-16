"""facts_pushes, facts_capture, facts_loops and facts_ranges check the first and later trips."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('write', [
    'data = []', 'data.clear()', 'empty(@data)', 'later(1 @data)',
    'let f = @empty; f(@data)',
    'let f = ($capture @data) => { data.clear() }; f()',
    'defer empty(@data)',
    'let copy = data; copy.clear(); data = copy',
    'let other:array<int64> = []; [data other] = [other data]',
    'loop @v in data { v = 0 }; data.clear()',
    'data.clear(); data.extend(data)',
    'if i =? 1 { data.clear(); continue }',
    'if i =? 2 { data = [0] }',
    'global', 'inclusive', 'nonzero', 'skipped', 'before', 'after', 'short',
])
def test_block_reload(compiler, tmp_path, write):
    start, size, index, init = 0, 4, 'offset', 'let data:array<int64> = []'
    before = after = ''
    if write == 'global':
        init, write = '', 'mutate()'
    elif write == 'inclusive':
        index, write = 'offset+1', ''
    elif write == 'nonzero':
        start, write = 1, ''
    elif write == 'skipped':
        before, write = 'if i =? 0 continue', ''
    elif write == 'before':
        before, write = 'printl(data[offset])', ''
    elif write == 'after':
        after, write = 'data.clear()', ''
    elif write == 'short':
        size, write = 3, ''
    path = tmp_path / 'block.dewy'
    path.write_text(f'''
let data:array<int64> = []
mutate = ():>void => {{ data.clear() }}
empty = (@a:array<int64>):>void => {{ a.clear() }}
later = (_:int64 @a:array<int64>):>void => {{ empty(@a) }}
block = ():>array<int64> => {{
    let xs:array<int64> = []
    loop i in [0..{size}) {{ xs.push(i) }}
    xs
}}
run = ():>void => {{
    {init}
    loop i in [{start}..8) {{
        let offset = i%4
        {before}
        if offset =? 0 {{ data = block() }}
        {after}
        printl(data[{index}])
        {write}
    }}
}}
run()
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and ('cannot prove index' in text or 'index is not in bounds' in text) and f'data[{index}]' in text, text
