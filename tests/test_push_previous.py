"""facts_capture.dewy carries the old in-bounds entries of the actual push receiver."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401


WRITES = {
    'unchanged': '',
    'borrow': 'let alias = @xs\nalias[0] = Row[]',
    'private_capture': 'let f = ($capture xs):>array<Row> => { xs = [Row[]]; xs }\nxs = f()',
    'shared_capture': 'let v = xs\nlet f = ($capture @v):>void => { v = [Row[]] }\nf()\nxs = v',
    'function_value': 'let f:<(@v:array<Row>):>void> = @reset\nf(@xs)',
    'unpack': 'let y = [Row[]]\n[xs y] = [y xs]',
    'callee': 'reset(@xs)',
    'defer': 'defer reset(@xs)',
    'place_loop': 'loop @v in xs { v = Row[] }',
    'copy': 'let old = xs\nxs = [Row[]]\nold = xs\nxs = old',
    'self_extend': 'xs.extend(xs)\nxs[0] = Row[]',
    'later_argument': 'use(xs @xs)',
    'global': 'reset_global()',
    'push_argument': '',
    'empty': 'xs = []',
    'inclusive': '',
    'new_element': '',
    'after': '',
}


@pytest.mark.parametrize('path', WRITES)
def test_push_previous(compiler, tmp_path, path):
    global_write = path == 'global'
    glob = 'let xs = [Row[]]\nreset_global = () => { xs = [Row[]] }' if global_write else ''
    setup = '' if global_write else 'let xs = [Row[]]'
    index = {'inclusive': 'xs.length', 'new_element': '1'}.get(path, '0')
    arg = 'prepare(@xs)' if path == 'push_argument' else 'Row[]'
    after = 'xs[0] = Row[]' if path == 'after' else ''
    source = tmp_path / 'label.dewy'
    source.write_text(f'''Row:type = [labels:dict<int int> = []]
{glob}
reset = (@v:array<Row>) => {{ v = [Row[]] }}
use = (old:array<Row> @v:array<Row>) => {{ v = [Row[]] }}
prepare = (@v:array<Row>) => {{ v = [Row[]]; Row[] }}
run = (k:int) => {{
    {setup}
    if xs.is_empty return
    xs[0].labels[k] = 2
    {{
{indent(WRITES[path], '        ')}
    }}
    xs.push({arg})
    {after}
    if xs.is_empty return
    printl(xs[{index}].labels[k])
}}
run(3)
''')
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        assert f'printl(xs[{index}].labels[k])' in result.stderr, result.stderr
