"""facts_pushes and facts_slice_prep only request a loop fixed point for array reads."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('change', [
    'p = []', 'p = other', 'p.clear()', 'empty_row(@p)',
    'let f = @empty_row; f(@p)',
    'let f = ($capture @p) => { p.clear() }; f()',
    'defer empty_row(@p)',
    'later(1 @p)',
    'let old = p; old.clear(); p = old',
    '[p other] = [other p]',
    'loop @v in p { v = 0 }; p.clear()',
    'p.clear(); p.extend(p)',
    'global', 'inclusive',
])
def test_row_backedge(compiler, tmp_path, change):
    init = 'let p = a'
    index = 2
    if change == 'global':
        init, change = '', 'mutate()'
    elif change == 'inclusive':
        index, change = 3, ''
    path = tmp_path / 'row.dewy'
    path.write_text(f'''
Row:type = array<int64 length=[3]>
let p:array<int64> = [1 2 3]
mutate = ():>void => {{ p.clear() }}
empty_row = (@r:array<int64>):>void => {{ r.clear() }}
later = (_:int64 @r:array<int64>):>void => {{ empty_row(@r) }}
step = (a:Row b:Row):>void => {{
    {init}
    let other:array<int64> = []
    loop _ in [0..2) {{
        printl(p[{index}])
        p = b
        {change}
    }}
}}
step([1 2 3] [4 5 6])
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and ('cannot prove index' in text or 'index is not in bounds' in text) and f'p[{index}]' in text, text
