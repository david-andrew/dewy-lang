"""facts_numeric.dewy uses the current nonnegative exact operand at each shift."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401
from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish

# Each path makes the second operand base zero. In particular a fact about
# the captured first value cannot constrain a fresh read after the change.
WRITES = {
    'unchanged': '',
    'borrow': 'let held = @x\nheld = 0',
    'private_capture': 'let f = ($capture x):>int => { x = 0; x }\nx = f()',
    'shared_capture': 'let f = ($capture @x):>void => { x = 0 }\nf()',
    'function_value': 'let f:<(@v:int):>void> = @zero\nf(@x)',
    'unpack': 'let other = 1\n[x other] = [0 1]',
    'callee': 'zero(@x)',
    'defer': 'if true { defer x = 0 }',
    'place_loop': 'let values = [0]\nloop @v in values { x = v }',
    'copy_between_writes': 'x = 1\nlet copy = x\nx = copy-1',
    'self_extend': 'let row = [1]\nrow.extend(row)\nx = 2-row.length',
    'later_argument': 'use(x @x)',
    'global_call': 'let ignored = score()',
}


@pytest.mark.parametrize('path', WRITES)
def test_exact_left_shift_writes(compiler, tmp_path, path):
    setup = 'let x = n' if path != 'global_call' else 'x = n'
    glob = '' if path != 'global_call' else 'let x:int = 0\nscore = ():>int => { x = 0; 7 }'
    source = tmp_path / 'shift.dewy'
    source.write_text(f'''{glob}
zero = (@v:int) => {{ v = 0 }}
use = (old:int @v:int) => {{ v = old-old }}
check = (n:int) => {{
    {setup}
    if x <=? 0 return
    let before = x << 80
    $assert before >? 0
{indent(WRITES[path], '    ')}
    let after = x << 80
    $assert after >? 0
}}
check(1)
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert run.returncode == 0, run.stderr
    else:
        assert run.returncode != 0, source.read_text()
        assert 'error:' in run.stderr and '$assert after' in run.stderr, run.stderr


@pytest.mark.parametrize('body', [
    'let xs:array<int> = []\n    printl(xs[x << 80])',
    'let xs = [1 2]\n    loop i in [0..xs.length] { printl(xs[i << 80]) }',
    '$assert (x << 80) <=? int64.max',
    '$assert (x << 80) =? 0',
    "let word:int64<overflow='wrap'> = 1 << 62\n    $assert (word << 1) >? 0",
])
def test_exact_left_shift_bounds(compiler, tmp_path, body):
    source = tmp_path / 'limit.dewy'
    source.write_text(f'''check = (x:int) => {{
    if x <=? 0 return
    {body}
}}
check(1)
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode != 0 and 'error:' in run.stderr, run.stderr
    assert body.splitlines()[-1].strip() in run.stderr, run.stderr


@pytest.mark.parametrize('count', ['k', '1'])
def test_shift_narrowing_hint(client, tmp_path, count):
    """facts_ranges.dewy keeps the count hint only for an unbounded count."""
    text = f'''bit = (n:int k:int):>int64 & no panics => {{
    if n <=? 0 or k <? 0 return 0
    let value = n << {count}
    $assert value >? 0
    n << {count}
}}
printl(bit(1 2))
'''
    path, diags = publish(client, tmp_path, 'bit.dewy', text)
    # Range proofs run after the editor's first, syntax-only publish.
    while not diags:
        message = client.receive()
        if message.get('method') == 'textDocument/publishDiagnostics':
            diags = message['params']['diagnostics']
            break
    [d] = assert_same_as_cli(path, diags, 'error', 'fits in int64')
    assert ('bound the shift count first' in hover_at(client, path, d)) == (count == 'k')
