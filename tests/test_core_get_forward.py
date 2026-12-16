"""facts_capture may use a forwarded get only for the fields actually read."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('change', [
    'p.xs.clear()',
    'p.i = p.xs.length',
    'clear(@p)',
    'let f = @clear; f(@p)',
    'let f = ($capture @p) => { p.xs.clear() }; f()',
    '{ defer clear(@p) }',
    'let other = p; other.xs.clear(); p = other',
    'let other = p; other.xs.clear(); [p other] = [other p]',
    'p.xs.clear(); p.xs.extend(p.xs)',
    'later(0 @p)',
    'loop @x in p.xs { x = 2 }; p.i = p.xs.length',
    'global',
    'other',
    'p.xs.get(0)',
    '{ p.i = 0; p.xs.get(p.i) }',
    '{ if p.xs.length =? 0 return 1; p.xs.get(p.i) }',
    'empty',
    'inclusive',
])
def test_get_forward_rejection(compiler, tmp_path, change):
    body = 'p.xs.get(p.i)'
    guard = 'if peek(p) =? none return 0'
    binding = 'let p = arg'
    if change.startswith(('p.xs.get', '{ p.i', '{ if')):
        body, change = change, ''
    elif change == 'other':
        guard, change = 'if peek(other) =? none return 0', ''
    elif change == 'global':
        binding, change = '', 'mutate()'
    elif change == 'empty':
        guard, change = 'if peek(p) not=? none return 0', ''
    elif change == 'inclusive':
        guard, change = 'if p.i >? p.xs.length return 0', ''
    path = tmp_path / 'peek.dewy'
    path.write_text(f'''
Cursor:type = [xs:array<int64> i:int64]
peek = (p:Cursor):>int64? => {body}
clear = (@c:Cursor):>void => {{ c.xs.clear() }}
later = (_:int64 @c:Cursor):>void => {{ clear(@c) }}
let p = Cursor[[1] 0]
mutate = ():>void => {{ clear(@p) }}
read = (arg:Cursor other:Cursor):>int64 => {{
    {binding}
    {guard}
    {change}
    p.xs[p.i]
}}
main = () => printl(read(Cursor[[2] 0] Cursor[[3] 0]))
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'error:' in text and '`p.xs[p.i]` needs' in text, text
