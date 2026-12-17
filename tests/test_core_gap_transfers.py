"""facts_capture conserves a pair of lengths only across exact transfers."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('write', [
    'right.clear()', 'left.clear()', 'right = []', 'right.truncate(0)',
    'clear(@right)', 'let a = @right; a.clear()', 'late(left @right)',
    'let f = @clear; f(@right)', 'let f = ($capture @right) => { right.clear() }; f()',
    'if pos >=? 0 { defer clear(@right) }',
    'let other = right; other.clear(); right = other',
    'let other:Array = []; [other right] = [right other]',
    'let xs = [right]; loop @x in xs { x.clear() }; right = xs[0]',
    'let xs:array<Array> = [[]]; xs.extend(xs); right = xs[1]',
    'pos += 1', 'let p = @pos; p += 1', 'empty', 'inclusive', 'wrong sum',
    'global', 'different', 'lost', 'interrupted', 'backwards', 'stale guard',
    'extra pop', 'same array', 'wrong condition', 'skipped push', 'too far',
])
def test_transfer_write(compiler, tmp_path, write):
    setup, step, guard, cond = 'let right = input', 'left.push(right.pop())', 'left.length+right.length', 'left.length <? pos'
    if write == 'global':
        setup, write = 'right = input', 'mutate()'
    elif write == 'empty':
        write = 'right = []'
    elif write == 'inclusive':
        cond, write = 'left.length <=? pos', ''
    elif write == 'wrong sum':
        guard, write = 'left.length+left.length', ''
    elif write == 'different':
        step, write = 'other.push(right.pop())', 'let other:Array = []'
    elif write == 'lost':
        write = 'loop left.length >? pos { left.pop(); right.clear() }'
    elif write == 'interrupted':
        write = 'loop left.length >? pos { right.push(left.pop()); right.clear(); break }'
    elif write == 'backwards':
        cond, step, write = 'left.length >? pos', 'right.push(left.pop())', ''
    elif write == 'stale guard':
        write = 'if pos >=? 1 { right.clear() }'
    elif write == 'extra pop':
        step, write = 'left.push(right.pop()); _ = right.pop()', ''
    elif write == 'same array':
        step, write = 'left.push(left.pop())', ''
    elif write == 'wrong condition':
        cond, write = 'right.length <? pos', ''
    elif write == 'skipped push':
        step, write = 'let x = right.pop(); if x <? 0 continue; left.push(x)', ''
    elif write == 'too far':
        guard, write = 'left.length+right.length+1', ''
    rejected(compiler, tmp_path, f'''
Array:type = array<int>
let right:Array = []
mutate = ():>void => {{ right.clear() }}
clear = (@a:Array):>void => {{ a.clear() }}
late = (_:Array @a:Array):>void => {{ clear(@a) }}
seek = (@left:Array input:Array pos:int) => {{
    {setup}
    if pos >? {guard} return
    {write}
    loop {cond} {{ {step} }}
    printl(right)
}}
let a = [1]
seek(@a [2] 2)
''', 'error: pop() of an empty array' if write in (
        'right.clear()', 'right = []', 'right.truncate(0)', 'let a = @right; a.clear()',
        'let other = right; other.clear(); right = other',
        'let other:Array = []; [other right] = [right other]',
    ) else 'cannot prove pop()')


@pytest.mark.parametrize('total, change', [
    ('left.length+left.length', ''), ('left.length+spare.length', ''),
    ('left.length+right.length+1', ''), ('left.length+right.length', 'right.clear()'),
    ('left.length+right.length', 'let copy = right; copy.clear(); right = copy'),
    ('left.length+right.length', 'reset(@right)'),
    ('left.length+right.length', 'loop left.length >? pos { _ = left.pop() }'),
])
def test_sibling_lengths(compiler, tmp_path, total, change):
    rejected(compiler, tmp_path, f'''
reset = (@xs:array<int>) => {{ xs.clear() }}
Gap:type = [
    left:array<int>
    right:array<int>
    spare:array<int>
    length = () => {total}
    seek = (pos:int) => {{
        if pos <? 0 or pos >? length return
        {change}
        loop left.length <? pos {{ left.push(right.pop()) }}
    }}
]
let g = Gap[[1] [2] [3]]
g.seek(2)
printl(g)
''', 'error: pop() of an empty array' if change.endswith(('right.clear()', 'right = copy'))
        else 'cannot prove pop()')
