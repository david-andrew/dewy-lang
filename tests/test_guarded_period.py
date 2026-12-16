"""facts_numeric.dewy applies a late guard to the two captured subtraction operands."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401
from tests.test_exact_left_shift import WRITES


@pytest.mark.parametrize('path', WRITES)
@pytest.mark.parametrize('operand', ['left', 'right'])
def test_guarded_period_snapshots(compiler, tmp_path, path, operand):
    # The write sets x to zero. The new difference is positive, the
    # captured one is -2, so 1 % period will be -1 for either operand.
    setup = 'let x = n' if path != 'global_call' else 'x = n'
    glob = '' if path != 'global_call' else 'let x:int = 0\nscore = ():>int => { x = 0; 7 }'
    a, b, inputs = ('x', 'start', '-4 -2') if operand == 'left' else ('start', 'x', '4 2')
    source = tmp_path / 'period.dewy'
    source.write_text(f'''{glob}
zero = (@v:int) => {{ v = 0 }}
use = (old:int @v:int) => {{ v = old-old }}
check = (n:int start:int) => {{
    {setup}
    let period = {a}-{b}
{indent(WRITES[path], '    ')}
    if {a} <=? {b} or period =? 0 return
    let r = 1%period
    $assert r >=? 0
}}
check({inputs})
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert run.returncode == 0, run.stderr
    else:
        assert run.returncode != 0, source.read_text()
        assert 'error:' in run.stderr and '$assert r' in run.stderr, run.stderr


@pytest.mark.parametrize('items', ['[]', '[7]'])
def test_guarded_period_inclusive(compiler, tmp_path, items):
    source = tmp_path / 'endpoint.dewy'
    source.write_text(f'''pick = (trace:array<int> first:int) => {{
    let t:int = trace.length
    let period = t-first
    if first <? 0 or first >? t return
    printl(1%period)
}}
let xs:array<int> = {items}
pick(xs xs.length)
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode != 0 and 'divisor' in run.stderr, run.stderr
