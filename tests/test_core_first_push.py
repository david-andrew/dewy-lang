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


ROWS = '''
clear_row = (@row:array<int>):>void => row.clear()
clear_rows = (@rows:array<array<int>>):>void => rows.clear()
group = (starts:array<int>):>void => {{
    let out:array<array<int>> = []
    let stop:int = -1
    {before}
    loop start in starts {{
        if start <? 0 continue
        if start >? stop {{ out.push([start]) }}
        stop = start+1
        {write}
        printl({read})
    }}
}}
main = () => group([-1 0 1 5])
'''


# What the rule needs is out's length, which a write to one of its elements leaves alone,
# whatever name the element has.
@pytest.mark.parametrize('before, write, expected', [
    ('', 'let row = @out[out.length-1]; row.push(7)', '2 3 2'),
    ('', 'let row = @out[out.length-1]; row.clear()', '0 0 0'),
    ('', 'let row = @out[out.length-1]; row = [7 8 9]', '3 3 3'),
    ('', 'let row = @out[out.length-1]; clear_row(@row)', '0 0 0'),
    ('', 'let row = @out[out.length-1]; let same = @row; same.push(7)', '2 3 2'),
    ('', 'let row = @out[out.length-1]; defer row.push(7)', '1 2 1'),
    # (a name for an element of a name for out)
    ('', 'let r = @out; let row = @r[r.length-1]; row.push(7)', '2 3 2'),
    ('let r = @out', 'let row = @r[r.length-1]; row.push(7)', '2 3 2'),
    ('let r = @out', 'if r.length =? 0 { continue }', '1 1 1'),
])
def test_first_push_keeps_length(compiler, tmp_path, before, write, expected):
    path = tmp_path / 'rows.dewy'
    path.write_text(ROWS.format(before=before, write=write, read='out[out.length-1].length'))
    result = subprocess.run([compiler, path], capture_output=True, text=True, timeout=patience(30))
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.split() == expected.split()


@pytest.mark.parametrize('before, write', [
    ('', 'let r = @out; if r.length >? 0 { r.pop(); }'),
    ('let r = @out', 'if r.length >? 0 { r.pop(); }'),
    ('let r = @out; let q = @r', 'if q.length >? 0 { q.pop(); }'),
    ('let r = @out', 'r.clear()'), ('let r = @out', 'r = []'), ('let r = @out', 'clear_rows(@r)'),
    ('let r = @out', 'defer r.clear()'), ('let r = @out', 'loop i in [0..2) { r.clear() }'),
    ('let r = @out', 'if start =? 1 { r.clear() }'),
    ('let r = @out', 'let row = @r[r.length-1]; row.push(7); r.clear()'),
    ('', 'let row = @out[out.length-1]; row.push(7); out.clear()'),
])
def test_first_push_whole_array_written(compiler, tmp_path, before, write):
    path = tmp_path / 'rows.dewy'
    path.write_text(ROWS.format(before=before, write=write, read='out[out.length-1].length'))
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'in bounds' in text, text


# The same writes against rules about the elements' own lengths.
@pytest.mark.parametrize('before, write', [
    ('', 'let row = @out[out.length-1]; row.clear()'),
    ('', 'let row = @out[out.length-1]; clear_row(@row)'),
    ('let r = @out', 'let row = @r[r.length-1]; row = []'),
])
def test_first_push_element_length_written(compiler, tmp_path, before, write):
    path = tmp_path / 'rows.dewy'
    path.write_text(ROWS.format(before=before, write=write, read='out[out.length-1][0]'))
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'out[out.length-1][0]' in text and 'in bounds' in text, text
