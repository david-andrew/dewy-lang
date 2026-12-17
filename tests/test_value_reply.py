"""effect_scan.dewy must still see the writes behind a record result."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401


WRITES = {
    'unchanged': '',
    'borrow': 'let other = @a\nother.clear()',
    'private_capture': 'let f = ($capture a):>array<int> => { a.clear(); a }\na = f()',
    'shared_capture': 'let x = a\nlet f = ($capture @x):>void => { x.clear() }\nf()\na = x',
    'function_value': 'let f:<(@v:array<int>):>void> = @empty_values\nf(@a)',
    'unpack': 'let y = 7\n[a y] = [[] 8]',
    'callee': 'empty_values(@a)',
    'defer': 'defer a.clear()',
    'place_loop': 'let xs = [[1]]\nloop @v in xs { a = v; a.clear() }',
    'copy_between_writes': 'a = [1]\nlet copy = a\na = copy\na.clear()',
    'self_extend': 'a.extend(a)\na.clear()',
    'later_argument': 'use(a @a)',
    'global_call': 'empty_global()',
    'initializer': '',
    'empty': 'a = []',
    'inclusive': '',
}


@pytest.mark.parametrize('rows', [False, True])
@pytest.mark.parametrize('path', WRITES)
def test_value_reply(compiler, tmp_path, path, rows):
    global_write = path in ('global_call', 'initializer')
    setup = '' if global_write else 'let a = items'
    glob = '' if not global_write else '''let a = [1]
empty_global = ():>void => { a.clear() }
payload = ():>array<int> => { a.clear(); [1] }'''
    formal, arg = ('', '') if global_write else ('@a:array<int>', '@a')
    value = 'payload()' if path == 'initializer' else 'a'
    index = 'a.length' if path == 'inclusive' else 'i'
    # A membership contract demands the inventory for arrays of value records.
    contract = '''Bag:type = [items:array<int>]
Key:type = [i:int]
contains = (b:Bag k:Key):>bool => k.i >=? 0 and k.i <? b.items.length
at = (b:Bag k:Key<(in? b)>):>int => b.items[k.i]''' if rows else ''
    result_type = 'array<Reply>' if rows else 'Reply'
    literal = f'[Reply[{value}]]' if rows else f'Reply[{value}]'
    source = tmp_path / 'reply.dewy'
    source.write_text(f'''{contract}
{glob}
Reply:type = [body:array<int>]
empty_values = (@v:array<int>) => {{ v.clear() }}
use = (old:array<int> @v:array<int>) => {{ v.clear() }}
route = ({formal}):>{result_type} => {{
{indent(WRITES[path], '    ')}
    {literal}
}}
peek = (items:array<int> i:int) => {{
    {setup}
    if i <? 0 or i >=? a.length return
    let reply = route({arg})
    printl([a[{index}] reply])
}}
peek([1] 0)
''')
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        assert 'printl([a[' in result.stderr, result.stderr
