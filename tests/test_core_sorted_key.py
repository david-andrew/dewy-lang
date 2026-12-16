"""facts_capture relates only an ascending primary key to a previous value."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('write', [
    'bits = n+1', 'bits += 2', 'bump(@bits)', 'later(n @bits)',
    'let ref = @bits; ref += 2',
    'let f = @bump; f(@bits)',
    'let f = ($capture @bits) => { bits += 2 }; f()',
    'defer bump(@bits)',
    'let copy = bits; bump(@copy); bits = copy',
    'let other = 3; [bits other] = [other bits]',
    'let xs = [bits]; loop @v in xs { bump(@v) }; bits = xs[0]',
    'let xs = [n+1]; xs.extend(xs); bits = xs[1]',
    'if n =? 2 { bits = 10; continue }',
    'n += 2', 'let ref = @n; ref += 2', 'lens[x] = 1', 'rewrite(@lens)',
    'let ref = @lens; ref[x] = 1', 'let other = lens; [lens other] = [other lens]',
    'global', 'reverse', 'secondary', 'negative', 'mismatch', 'initial',
    'inclusive', 'empty', 'different', 'compound',
])
def test_sorted_key(compiler, tmp_path, write):
    init, seed, key, reverse = 'let bits:int = 0', 'let lens = input', '[lens[c] c]', ''
    guard, assign, lookup = 'n <? 1', 'bits = n', 'lens[x]'
    if write == 'global':
        init, write = 'bits = 0', 'mutate()'
    elif write == 'reverse':
        reverse, write = ' reverse=true', ''
    elif write == 'secondary':
        key, write = '[c lens[c]]', ''
    elif write == 'negative':
        key, write = '[-lens[c] c]', ''
    elif write == 'mismatch':
        key, write = '[input[c] c]', ''
        seed = 'let lens = input; lens[1] = 1'
    elif write == 'initial':
        init, write = 'let bits:int = 4', ''
    elif write == 'inclusive':
        guard, write = 'n <? -1', ''
    elif write == 'empty':
        key, write = '[] as array<int>', ''
    elif write == 'different':
        lookup, write = '5-lens[x]', ''
    elif write == 'compound':
        assign, write = 'bits += n', ''
    path = tmp_path / 'sorted.dewy'
    path.write_text(f'''
let bits:int = 0
mutate = ():>void => {{ bits += 3 }}
bump = (@p:int):>void => {{ p += 3 }}
later = (_:int @p:int):>void => {{ bump(@p) }}
rewrite = (@d:dict<int int>):>void => {{ d[1] = 1 }}
codes = (input:dict<int int>):>void => {{
    {seed}
    {init}
    loop x in lens.keys.sorted(key=(c) => {key}{reverse}) {{
        let n = {lookup}
        if {guard} or n >? 255 return
        {write}
        printl(1 << (n-bits))
        {assign}
    }}
}}
codes([1 -> 3 2 -> 2])
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    # A possible replacement also loses membership of the iterated key.
    assert result.returncode != 0 and (
        'shift count' in text or 'cannot prove the key is in the dictionary' in text
    ), text
