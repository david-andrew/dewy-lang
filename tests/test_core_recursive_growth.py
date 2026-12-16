"""facts_summaries, facts_capture and effect_classifiers verify recursive appends."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('change', [
    'code = []', 'code.clear()', 'empty(@code)', 'later(1 @code)',
    'let f = @empty; f(@code)',
    'let tmp = code; let f = ($capture @tmp) => { tmp.clear() }; f(); code = tmp',
    'defer empty(@code)',
    'let copy = code; copy.clear(); code = copy',
    'let xs:array<int64> = []; [code xs] = [xs code]',
    'loop @x in code { x = 0 }; code.clear()',
    'code.clear(); code.extend(code)',
    'loop x in xs.reversed { code.clear(); break }',
    'loop x in xs.reversed { empty(@code) }',
    'global', 'inclusive', 'retry',
])
def test_recursive_growth(compiler, tmp_path, change):
    use = 'i'
    after = ''
    if change == 'global':
        change = 'mutate()'
    elif change == 'inclusive':
        use, change = 'code.length', ''
    elif change == 'retry':
        # The first pass assumes equality. A second pass using only
        # non-shrinkage must revisit branches that equality ruled out.
        after, change = 'if code.length >? saved { code.clear() }', ''
    path = tmp_path / 'fork.dewy'
    path.write_text(f'''
let global_code:array<int64> = []
mutate = ():>void => {{ global_code.clear() }}
empty = (@a:array<int64>):>void => {{ a.clear() }}
later = (_:int64 @a:array<int64>):>void => {{ empty(@a) }}
emit = (@a:array<int64>):>int64 => {{
    let i = a.length
    a.push(0)
    i
}}
append = (@code:array<int64> n:int64 xs:array<int64>):>void => {{
    if n <=? 0 {{
        {change}
        return
    }}
    let i = emit(@code)
    let saved = code.length
    append(@code n-1 xs)
    {after}
    code[{use}] = n
}}
append(@global_code 3 [1])
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and ('cannot prove index' in text or 'index is not in bounds' in text) and f'code[{use}]' in text, text
