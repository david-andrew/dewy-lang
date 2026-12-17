"""facts_loops uses only the two current values on the true disjunction."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('write', [
    'j = 0', 'let a = @j; a = 0', 'zero(@j)', 'late(i @j)',
    'let f = @zero; f(@j)', 'let f = ($capture @j) => { j = 0 }; f()',
    'if j >=? 0 { defer zero(@j) }',
    'let copy = j; copy = 0; j = copy', 'let other = 0; [j other] = [other j]',
    'let xs = [j]; loop @v in xs { v = 0 }; j = xs[0]',
    'let xs = [0]; xs.extend(xs); j = xs[1]', 'i = 0', 'zero(@i)',
    'global', 'inclusive', 'empty', 'wrong', 'larger step', 'unguarded',
    'extra step', 'continue', 'indirect',
])
def test_disjunction(tmp_path, compiler, write):
    init, cond, step, branch = 'let j = n', 'i >? 0 or j >? 0', 'j -= 1', 'i >? 0'
    if write == 'global':
        init, write = 'j = n', 'mutate()'
    elif write == 'inclusive':
        cond, write = 'i >? 0 or j >=? 0', ''
    elif write == 'empty':
        write = 'let xs:array<int> = []; j = xs.get(0) ?? 0'
    elif write == 'wrong':
        cond, write = 'i >? 0 or n >? 0', ''
    elif write == 'larger step':
        step, write = 'j -= 2', ''
    elif write == 'unguarded':
        branch, write = 'i >? 0 and j >? 0', ''
    elif write == 'extra step':
        step, write = 'j -= 1; j -= 1', ''
    elif write == 'continue':
        write = 'if i >? 0 { j -= 1; continue }'
    elif write == 'indirect':
        cond, write = 'i >? 0 or positive(j)', 'if i >? 0 { i = 0 }'
    rejected(compiler, tmp_path, f'''
let j:int = 0
mutate = ():>void => {{ j = 0 }}
zero = (@x:int):>void => {{ x = 0 }}
late = (_:int @x:int):>void => {{ zero(@x) }}
positive = (x:int) => x >? 0
walk = (m:int n:int) => {{
    if m <? 0 or n <? 0 return
    let xs = fill(0 n+1)
    let i = m
    {init}
    loop {cond} {{
        printl(xs[j])
        {write}
        if {branch} {{ i -= 1 }} else {{ {step} }}
    }}
}}
walk(3 2)
''', 'cannot prove index is in bounds')
