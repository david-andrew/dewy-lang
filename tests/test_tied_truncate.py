"""facts_capture.dewy compares captured truncate arguments in tied writes."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401


WRITES = {
    'unchanged': '',
    'borrow': 'let other = @x\nother = 0',
    'private_capture': 'let f = ($capture x):>int64 => { x = 0; x }\nx = f()',
    'shared_capture': 'let f = ($capture @x):>void => { x = 0 }\nf()',
    'function_value': 'let f:<(@v:int64):>void> = @clear_count\nf(@x)',
    'unpack': 'let y = 7\n[x y] = [0 8]',
    'callee': 'clear_count(@x)',
    'defer': 'if true { defer x = 0 }',
    'place_loop': 'let xs:array<int64> = [0]\nloop @v in xs { x = v }',
    'copy_between_writes': 'x = 1\nlet copy = x\nx = copy - 1',
    'self_extend': 'let items = [1]\nitems.extend(items)\nx = items.length',
    'later_argument': 'use(x @x)',
    'global_call': 'let ignored = write_global()',
    'longer': '',
    'empty': '',
    'inclusive': '',
}


@pytest.mark.parametrize('path', WRITES)
def test_tied_truncate(compiler, tmp_path, path):
    setup = 'let x:int64 = n' if path != 'global_call' else 'x = n'
    glob = '' if path != 'global_call' else 'let x:int64 = 0\nwrite_global = ():>int => { x = 0; 1 }'
    extra = {'longer': 'p.lhs.push(1)', 'empty': 'p.lhs.clear()'}.get(path, '')
    use = 'p.rhs.truncate(x)' if path != 'inclusive' else 'p.rhs.truncate(x)\n    printl(p.rhs[p.rhs.length])'
    p = tmp_path / 'rollback.dewy'
    p.write_text(f'''{glob}
clear_count = (@v:int64) => {{ v = 0 }}
use = (old:int64 @v:int64) => {{ v = 0 }}
Pair:type = [
    lhs:array<int>
    rhs:array<int length =? lhs.length>
]
rollback = (@p:Pair n:int64<(>=? 0)>) => {{
    {setup}
    let old = x
{indent(WRITES[path], '    ')}
    if x <? 0 return
    {extra}
    p.lhs.truncate(old)
    {use}
}}
let pair = Pair[[1 2 3] [4 5 6]]
rollback(@pair 4)
printl(pair)
''')
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        expected = "p.rhs[p.rhs.length]" if path == "inclusive" else "tied fields"
        assert expected in result.stderr, result.stderr
