"""facts_compare.dewy and facts_arith.dewy reuse only the same exact difference."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401

WRITES = {
    'unchanged': '',
    'borrow': 'let alias = @x\nalias = 42',
    'private_capture': 'let f = ($capture x):>int => { x = 42; x }\nx = f()',
    'shared_capture': 'let v = x\nlet f = ($capture @v):>void => { v = 42 }\nf()\nx = v',
    'function_value': 'let f:<(@v:int):>void> = @change\nf(@x)',
    'unpack': 'let y = 7\n[x y] = [42 8]',
    'callee': 'change(@x)',
    'defer': 'defer x = 42',
    'place_loop': 'let vals = [42]\nloop @v in vals { x = v }',
    'copy': 'x = 43\nlet old = x\nx = old - 1',
    'self_extend': 'xs.extend(xs)\nx = xs.length + base',
    'later_argument': 'use(x @x)',
    'global': 'change_global()',
    'subtrahend': 'base = x + 1',
    'empty': 'xs = []',
    'inclusive': '',
    'reversed': '',
    'other': '',
}


@pytest.mark.parametrize('path', WRITES)
def test_guarded_difference(compiler, tmp_path, path):
    shared = path == 'global'
    glob = 'let x = 1\nchange_global = () => { x = 42 }' if shared else ''
    setup = '' if shared else 'let x = arg'
    op = '<=?' if path == 'inclusive' else '<?'
    index = {'reversed': 'base - x', 'other': 'x - delta'}.get(path, 'x - base')
    source = tmp_path / 'position.dewy'
    source.write_text(f'''{glob}
change = (@v:int) => {{ v = 42 }}
use = (old:int @v:int) => {{ v = 42 }}
select_item = (xs:array<int> arg:int base:int delta:int) => {{
    {setup}
    $runtime_assert(0 <=? x - base {op} xs.length)
    {{
{indent(WRITES[path], '        ')}
    }}
    printl(xs[{index}])
}}
select_item([3 4] 1 0 5)
''')
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        assert f'printl(xs[{index}])' in result.stderr, result.stderr
