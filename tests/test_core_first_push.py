"""facts_pushes needs the sentinel on every skipped trip and the length after a push."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('write', [
    'out = []', 'out.clear()', 'empty(@out)', 'later(stop @out)',
    'let ref = @out; ref.clear()', 'let f = @empty; f(@out)',
    'let f = ($capture @out) => { out.clear() }; f()',
    'defer empty(@out)',
    'let copy = out; copy.clear(); out = copy',
    'let other:array<int> = []; [out other] = [other out]',
    'loop @v in out { v = 0 }; out.clear()',
    'out.clear(); out.extend(out)',
    'if start =? 0 { out.clear(); continue }',
    'global', 'inclusive', 'empty', 'negative', 'before', 'alias', 'skip',
    'skip_alias', 'skip_capture', 'skip_defer', 'skip_unpack', 'unforced', 'after',
])
def test_first_push(compiler, tmp_path, write):
    init, alias, stop, index = 'let out:array<int> = []', '', 'let stop:int = -1', 'out.length-1'
    skip, before, after = 'if start <? 0 continue', '', ''
    middle = ''
    if write == 'global':
        init, write = '', 'mutate()'
    elif write == 'inclusive':
        index, write = 'out.length', ''
    elif write == 'empty':
        after, write = 'printl(out[out.length-1])', ''
    elif write == 'negative':
        skip, write = '', ''
    elif write == 'before':
        before, write = 'printl(out[out.length-1])', ''
    elif write == 'alias':
        alias, write = 'let other = @out', 'other.clear()'
    elif write == 'skip':
        skip, write = 'if start <? 0 { stop = 100; continue }', ''
    elif write == 'skip_alias':
        alias, skip, write = 'let other = @stop', 'if start <? 0 { other = 100; continue }', ''
    elif write == 'skip_capture':
        alias = 'let set = ($capture @stop) => { stop = 100 }'
        skip, write = 'if start <? 0 { set(); continue }', ''
    elif write == 'skip_defer':
        skip, write = 'if start <? 0 { defer change(@stop)\n            continue }', ''
    elif write == 'skip_unpack':
        skip, write = 'if start <? 0 { let x = 0; [stop x] = [100 0]; continue }', ''
    elif write == 'unforced':
        stop, write = 'let stop:int = 0', ''
    elif write == 'after':
        middle, write = 'out.clear()', ''
    path = tmp_path / 'group.dewy'
    path.write_text(f'''
let out:array<int> = []
mutate = ():>void => {{ out.clear() }}
empty = (@a:array<int>):>void => {{ a.clear() }}
later = (_:int @a:array<int>):>void => {{ empty(@a) }}
change = (@s:int):>void => {{ s = 100 }}
group = (starts:array<int>):>void => {{
    {init}
    {stop}
    {alias}
    loop start in starts {{
        {skip}
        {before}
        if start >? stop {{ out.push(start) }}
        stop = start+1
        {middle}
        printl(out[{index}])
        {write}
    }}
    {after}
}}
group([-1 0 1])
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'in bounds' in text and 'out[' in text, text
