"""facts_capture validates the entire rotation, independent of the helper name."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def rejected(compiler, tmp_path, source, error):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    text = run.stderr + run.stdout
    assert run.returncode != 0 and error in text, text


@pytest.mark.parametrize('write', [
    'a = 0', 'b = 0', 'let ref = @a; ref = 0', 'clear_one(@a)',
    'later(a @b)', 'let f = @clear_one; f(@a)',
    'let f = ($capture @a) => { a = 0 }; f()', 'defer clear_one(@a)',
    '[a b] = [0 0]', 'let copy = a; a = 0; b = copy',
    'let xs = [a]; loop @v in xs { v = 0 }; a = xs[0]',
    'let xs = [0]; xs.extend(xs); a = xs[1]', 'if b =? 0 return 0',
    'if b =? 0 break', 'global', 'unguarded', 'inclusive', 'empty',
    'wrong update', 'wrong return', 'wrong guard', 'reversed',
])
def test_local_gcd(compiler, tmp_path, write):
    init, test, pair, answer = 'let a = x', 'b not=? 0', '[b a%b]', 'a'
    guard = 'if p <=? 0 return'
    if write == 'unguarded':
        guard = write = ''
    elif write == 'inclusive':
        guard, write = 'if p <? 0 return', ''
    elif write == 'global':
        init, write = 'a = x', 'mutate()'
    elif write == 'empty':
        write = 'let xs:array<int> = []; a = xs.get(0) ?? 0'
    elif write == 'wrong update':
        pair, write = '[0 a%b]', ''
    elif write == 'reversed':
        pair, write = '[a%b b]', ''
    elif write == 'wrong return':
        answer, write = 'b', ''
    elif write == 'wrong guard':
        test, write = 'b >? 1', ''
    rejected(compiler, tmp_path, f'''
let a = 0
mutate = ():>void => {{ a = 0 }}
clear_one = (@v:int):>void => {{ v = 0 }}
later = (_:int @v:int):>void => {{ clear_one(@v) }}
gcd = (x:int y:int) => {{
    {init}
    let b = y
    loop {test} {{
        [a b] = {pair}
        {write}
    }}
    {answer}
}}
divide = (p:int x:int) => {{
    {guard}
    let g = gcd(x p)
    printl(p//g)
}}
divide(7 9)
''', 'p // g')
