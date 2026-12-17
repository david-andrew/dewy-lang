"""effect_classifiers.dewy reserves the no-write rule for bundled hashing."""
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
    'copy_between_writes': 'a = [1]\nlet copy = a\na = copy\na.clear()',
    'self_extend': 'a.extend(a)\na.clear()',
    'later_argument': 'use(a @a)',
    'global_call': 'let unused = write_global().hash',
    'user_hash': 'let unused = Key[1].hash',
    'nested_hash': 'let unused = [Key[1] 2].hash',
    'empty': 'a = []',
    'inclusive': '',
}


@pytest.mark.parametrize('path', WRITES)
def test_scalar_hash(compiler, tmp_path, path):
    shared = path in ('global_call', 'user_hash', 'nested_hash')
    setup = '' if shared else 'let a = items'
    glob = '' if not shared else '''let a = [1]
write_global = ():>int => { a.clear(); 1 }
Key:type = [id:int]
hash = (k:Key):>uint64 => { a.clear(); k.id.hash }'''
    index = 'a.length' if path == 'inclusive' else '0'
    p = tmp_path / 'hash.dewy'
    p.write_text(f'''{glob}
empty_values = (@v:array<int>) => {{ v.clear() }}
use = (old:array<int> @v:array<int>) => {{ v.clear() }}
peek = (items:array<int> n:int) => {{
    {setup}
    if a.is_empty return
    let h = [n "row"].hash
{indent(WRITES[path], '    ')}
    printl([a[{index}] h])
}}
peek([1] 42)
''')
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        assert 'printl([a[' in result.stderr, result.stderr
