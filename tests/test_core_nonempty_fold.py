"""facts_capture and facts_summaries need a positive input and every completed iteration."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('change', [
    'return []', 'break', 'continue', 'defer empty(@out)',
    'out.clear(); continue', 'empty(@out); continue',
    'let f = @empty; f(@out); continue',
    'let f = ($capture @out) => { out.clear() }; f(); continue',
    'later(1 @out); continue',
    'let old = out; old.clear(); out = old; continue',
    'let ys:array<int64> = []; [out ys] = [ys out]; continue',
    'loop @v in out { v = 0 }; out.clear(); continue',
    'out.clear(); out.extend(out); continue',
    'global', 'empty', 'inclusive', 'after', 'second_pop',
])
def test_fold_requires_push(compiler, tmp_path, change):
    init, after, arg, use = 'let out:array<int64> = []', '', '[1]', 'copy.pop()'
    cleanup = ''
    if change.startswith('defer '):
        cleanup, change = change, ''
    elif change == 'global':
        init, change = '', 'mutate(); continue'
    elif change == 'empty':
        arg, change = '[]', ''
    elif change == 'inclusive':
        use, change = 'copy[copy.length]', ''
    elif change == 'after':
        after, change = 'out.clear()', ''
    elif change == 'second_pop':
        use, change = 'copy.pop(); copy.pop()', ''
    path = tmp_path / 'fold.dewy'
    path.write_text(f'''
let out:array<int64> = []
mutate = ():>void => {{ out.clear() }}
empty = (@a:array<int64>):>void => {{ a.clear() }}
later = (_:int64 @a:array<int64>):>void => {{ empty(@a) }}
fold = (xs:array<int64>):>array<int64> => {{
    {init}
    loop x in xs {{
        loop out.length >=? 2 {{ out.pop(); }}
        {cleanup}
        if x =? 1 {{ {change} }}
        out.push(x)
    }}
    {after}
    out
}}
run = ():>int64 => {{
    let copy = fold({arg})
    {use}
}}
printl(run())
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    errors = ('cannot prove pop()', 'pop() of an empty array', 'index is not in bounds')
    assert result.returncode != 0 and any(error in text for error in errors) and use in text, text
