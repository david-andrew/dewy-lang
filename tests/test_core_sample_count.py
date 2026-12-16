"""facts_capture and facts_numeric may divide only the verified sample sum."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('change', [
    'let total:int64 = 1',
    'total += x; total += x',
    'total += x; corrupt(@total)',
    'let fn = @corrupt; fn(@total)',
    'let write = ($capture @total) => { total = int64.max }; write()',
    'let other:int64 = 0; [total other] = [int64.max 1]',
    'defer corrupt(@total)',
    'later(0 @total)',
    'let old = total; if old =? int64.max return 0; total = old + 1',
    'let copy = xs; copy.extend(copy); loop x in copy { total += x }',
    'loop @x in data { total += x }; total += 1',
    'data.clear(); data.push(1)',
    'wrong_divisor',
    'empty',
    'global',
])
def test_sample_sum_reject(compiler, tmp_path, change):
    before = 'let total:int64 = 0'
    loop = 'loop x in data { total += x }'
    guard = 'if data.length =? 0 return 0'
    after = ''
    divisor = 'data.length'
    if change == 'wrong_divisor':
        divisor = '1'
    elif change == 'empty':
        guard = ''
    elif change == 'global':
        before = ''
        after = 'mutate()'
    elif change.startswith('let total:'):
        before = change
    elif change.startswith(('let copy', 'loop @')):
        loop = change
    elif change.startswith('total += x;'):
        loop = f'loop x in data {{ {change} }}'
    else:
        after = change
    path = tmp_path / 'sample.dewy'
    path.write_text(f'''
let total:int64 = 0
mutate = ():>void => {{ total = int64.max }}
corrupt = (@t:int64):>void => {{ t = int64.max }}
later = (_:int64 @t:int64):>void => {{ corrupt(@t) }}
average = (xs:array<int32>):>int32 => {{
    let data = xs
    {guard}
    {before}
    {loop}
    {after}
    int32(total // {divisor})
}}
main = () => printl(average([1 2]))
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'error:' in text and 'int32(total //' in text, text
