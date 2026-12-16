"""facts_maps and facts_slice_prep check every store before assuming a payload sign."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('write', [
    'v[i+1] = -1', 'v[i+1] = x-1', 'v = [1 -> -1]', 'bad(@v)', 'later(i @v)',
    'let alias = @v; alias[1] = -1',
    'let f = @bad; f(@v)',
    'let f = ($capture @v) => { v[1] = -1 }; f()',
    'defer bad(@v)',
    'let copy = v; copy[1] = -1; v = copy',
    'let other:Table = [1 -> -1]; [v other] = [other v]',
    'let tables = [v]; loop @t in tables { bad(@t) }; v = tables[0]',
    'let tables:array<Table> = [[1 -> -1]]; tables.extend(tables); v = tables[1]',
    'if i =? 0 { v[1] = -1; continue }',
    'v.insert_if_absent(i+2 -1);',
    'if i >? 0 { v[i] = -1; let a = v.get(i) ?? 0; if a <? xs.length printl(xs[a]); return }',
    'global', 'initial', 'alias', 'inclusive', 'empty', 'fallback', 'prior', 'loop',
])
def test_dict_sign(compiler, tmp_path, write):
    init, test, fallback = 'let v:Table = [0 -> 0]', '<?', 0
    start, end = 'loop i in [0..xs.length) {', ''
    if write == 'global':
        init, write = 'v = [0 -> 0]', 'mutate()'
    elif write == 'alias':
        init, write = init + '; let alias = @v', 'alias[1] = -1'
    elif write == 'initial':
        init, write = 'let v:Table = [0 -> -1 1 -> 0]', ''
    elif write == 'inclusive':
        test, write = '<=?', ''
    elif write == 'empty':
        init, fallback, write = 'let v:Table = []', -1, ''
    elif write == 'fallback':
        fallback, write = -1, ''
    elif write == 'prior':
        init, write = init + '; v[0] = -1', ''
    elif write == 'loop':
        start, end, write = 'let i = 0; loop i <? xs.length {', 'i += 1', 'v[i+1] = -1'
    path = tmp_path / 'walk.dewy'
    path.write_text(f'''
Table:type = dict<int int>
let v:Table = []
mutate = ():>void => {{ v[1] = -1 }}
bad = (@a:Table):>void => {{ a[1] = -1 }}
later = (_:int @a:Table):>void => {{ bad(@a) }}
walk = (xs:array<int>):>void => {{
    {init}
    {start}
        let x = v.get(i) ?? {fallback}
        if x {test} xs.length printl(xs[x])
        v[i+1] = x+1
        {write}
        {end}
    }}
}}
walk([1 2 3])
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'cannot prove index' in text and 'xs[' in text, text
