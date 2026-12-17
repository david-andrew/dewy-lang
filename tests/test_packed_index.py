"""facts_numeric.dewy and facts_changes.dewy preserve packed indices."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401


WRITES = {
    'unchanged': '',
    'borrow': 'let other = @a\nother.clear()',
    'private_capture': 'let f = ($capture a):>array<int> => { a.clear(); a }\na = f()',
    'shared_capture': 'let f = ($capture @a):>void => { a.clear() }\nf()',
    'function_value': 'let f:<(@v:array<int>):>void> = @empty_values\nf(@a)',
    'unpack': 'let y = 7\n[a y] = [[] 8]',
    'callee': 'empty_values(@a)',
    'defer': 'if true { defer a.clear() }',
    'place_loop': 'let xs = [[1]]\nloop @v in xs { a = v; a.clear() }',
    'copy_between_writes': 'let copy = a\na = copy\na.clear()',
    'self_extend': 'let copy = a\ncopy.extend(copy)\nbit = copy.length*64-1',
    'later_argument': 'use(a @a)',
    'global_call': 'let ignored = write_global()',
    'empty': 'a = []',
    'inclusive': 'bit = width',
    'dividend': 'bit = n',
    'different_width': '',
    'different_divisor': '',
    'negative': 'bit = -1',
}


@pytest.mark.parametrize('path', WRITES)
def test_packed_index(compiler, tmp_path, path):
    setup = 'let a = items' if path != 'global_call' else 'a = items'
    glob = '' if path != 'global_call' else 'let a = [1]\nwrite_global = ():>int => { a.clear(); 1 }'
    width = '65' if path == 'different_width' else '64'
    divisor = '63' if path == 'different_divisor' else '64'
    p = tmp_path / 'packed.dewy'
    p.write_text(f'''{glob}
empty_values = (@v:array<int>) => {{ v.clear() }}
use = (old:array<int> @v:array<int>) => {{ v.clear() }}
lookup = (items:array<int> n:int) => {{
    {setup}
    let width = a.length*{width}
    if width =? 0 return
    let bit = n%width
{indent(WRITES[path], '    ')}
    printl(a[bit//{divisor}])
}}
lookup([1] 64)
''')
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        assert 'printl(a[bit//' in result.stderr, result.stderr


@pytest.mark.parametrize('path', [k for k in WRITES if k not in ('different_width', 'different_divisor', 'dividend', 'negative')])
def test_checked_selector_effect(compiler, tmp_path, path):
    # A generic index retains its original syntax too. The checked selector
    # still executes, so a write in it must invalidate a loop-entry bound.
    setup = 'let a = items' if path != 'global_call' else 'a = items'
    glob = '' if path != 'global_call' else 'let a = [1]\nwrite_global = ():>int => { a.clear(); 1 }'
    change = WRITES[path]
    if path == 'shared_capture':
        change = 'let x = a\nlet f = ($capture @x):>void => { x.clear() }\nf()\na = x'
    if path == 'self_extend':
        change = 'a.extend(a)\na.clear()'
    index = 'a.length' if path == 'inclusive' else '0'
    p = tmp_path / 'selector.dewy'
    p.write_text(f'''{glob}
empty_values = (@v:array<int>) => {{ v.clear() }}
use = (old:array<int> @v:array<int>) => {{ v.clear() }}
selector = (@a:array<int>):>int => {{
{indent(change if path not in ('global_call', 'inclusive') else '', '    ')}
    0
}}
probe = <T>(items:array<int> tag:T) => {{
    {setup}
    if a.is_empty return
    let hits = [0]
    loop i in [0..3) {{
        printl([tag a[{index}]])
        hits[{('write_global()' if path == 'global_call' else 'selector(@a)')}] += 1
    }}
    printl(hits)
}}
probe([1] "key")
''')
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        assert 'printl([tag a[' in result.stderr, result.stderr
