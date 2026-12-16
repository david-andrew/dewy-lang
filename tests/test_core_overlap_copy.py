"""facts_ranges requires the same unmodified, growing source at every step."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('change', [
    'out.clear()',
    'reset(@out)',
    'let fn = @reset; fn(@out)',
    'let wipe = ($capture @out) => { out.clear() }; wipe()',
    'defer out.clear()',
    'later(k @out)',
    'let snapshot = out; snapshot.clear(); out = snapshot',
    'let empty:array<uint8> = []; let z = 1; [out z] = [empty 0]',
    'if k =? 0 continue',
    'out.clear(); out.extend(out)',
    'loop @x in out { x = 0 }; out.clear()',
    'change_global()',
    'zero_offset',
    'inclusive_end',
])
def test_unproved_overlap(compiler, tmp_path, change):
    guard = '1 <=? offset <=? out.length'
    args = '@out:array<uint8> offset:int64 length:int64'
    setup = ''
    if 'capture' in change:
        args = 'seed:array<uint8> offset:int64 length:int64'
        setup = 'let out = seed'
    if change == 'zero_offset':
        guard = '0 <=? offset <=? out.length'
        change = ''
    if change == 'inclusive_end':
        guard = '1 <=? offset <=? out.length + 1'
        change = ''
    if change == 'change_global()':
        args = 'offset:int64 length:int64'
    path = tmp_path / 'overlap.dewy'
    path.write_text(f'''
let out:array<uint8> = [1]
change_global = ():>void => {{ out.clear() }}
reset = (@a:array<uint8>):>void => {{ a.clear() }}
later = (_:int64 @a:array<uint8>):>void => {{ a.clear() }}
copy = ({args}):>void => {{
    {setup}
    if not ({guard}) return
    let start = out.length - offset
    loop k in [0..length) {{
        {change}
        out.push(out[start + k])
    }}
}}
main = () => printl(1)
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and '`out[start + k]` needs' in text, text
