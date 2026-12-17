"""facts_pushes and facts_ranges validate every write before assuming row width."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('change', [
    'row.clear()', 'let ref = @row; ref.clear()', 'shorten(@row)',
    'let f = @shorten; f(@row)', 'let f = ($capture @row) => { row.clear() }; f()',
    'late(i @row)', 'let copy = row; copy.clear(); row = copy',
    'let other:Row = []; [row other] = [other row]', 'row.clear(); row.extend(row)',
    'let xs = [row]; loop @v in xs { v.clear() }; row = xs[0]',
    'if i >=? 0 { defer shorten(@row) }', 'global row',
    'rows.push([])', 'rows[0] = []', 'rows[0].clear()', 'let ref = @rows; ref.push([])',
    'append_short(@rows)', 'let f = @append_short; f(@rows)',
    'let f = ($capture @rows) => { rows.push([]) }; f()', 'later(i @rows)',
    'let copy = rows; copy.push([]); rows = copy',
    'let extra:Table = [[]]; [rows extra] = [extra rows]',
    'loop @v in rows { v.clear() }', 'rows.push([]); rows.extend(rows)',
    'defer append_short(@rows)', 'global table', 'after loop', 'after alias',
    'empty', 'two seeds', 'inclusive', 'short loop', 'conditional', 'continue',
    'break', 'changed count', 'other push', 'different index', 'wrong width',
])
def test_table(tmp_path, compiler, change):
    seed, init, stop = 'let rows = [fill(0 n+1)]', 'let row = [i]', 'n'
    event, index, after = '', 'n', ''
    if change == 'global table':
        seed, change = 'rows = [fill(0 n+1)]', 'mutate()'
    elif change == 'global row':
        init, change = 'row = [i]', 'trim()'
    elif change == 'after loop':
        after, change = 'rows.push([])', ''
    elif change == 'after alias':
        after, change = 'let alias = @rows; alias.push([])', ''
    elif change == 'empty':
        seed, change = 'let rows:Table = [[]]', ''
    elif change == 'two seeds':
        seed, change = 'let rows:Table = [fill(0 n+1) []]', ''
    elif change == 'inclusive':
        index, change = 'n+1', ''
    elif change == 'short loop':
        stop, change = 'n-1', ''
    elif change == 'conditional':
        event, change = 'if i =? j continue', ''
    elif change in ('continue', 'break'):
        event, change = 'if j =? n ' + change, ''
    elif change == 'changed count':
        change = 'n += 1'
    elif change == 'other push':
        change = 'if i >? 1 { rows.push([]); continue }'
    elif change == 'different index':
        index, change = 'm', ''
    elif change == 'wrong width':
        seed, change = 'let rows = [fill(0 n)]', ''
    rejected(compiler, tmp_path, f'''
Row:type = array<int>
Table:type = array<Row>
let rows:Table = []
let row:Row = []
mutate = ():>void => {{ rows.push([]) }}
trim = ():>void => {{ row.clear() }}
shorten = (@x:Row):>void => {{ x.clear() }}
append_short = (@a:Table):>void => {{ a.push([]) }}
late = (_:int @x:Row):>void => {{ shorten(@x) }}
later = (_:int @x:Table):>void => {{ append_short(@x) }}
make = (m:int n:int) => {{
    if m <? 0 or n <? 0 return
    {seed}
    loop i in [1..m] {{
        {init}
        loop j in [1..{stop}] {{
            {event}
            row.push(j)
        }}
        {change}
        rows.push(row)
    }}
    {after}
    loop r in rows {{ printl(r[{index}]) }}
}}
make(3 2)
''', 'index is not in bounds' if index == 'n+1' else 'cannot prove index is in bounds')


@pytest.mark.parametrize('change', [
    'if i >? 1 { row.clear() }',
    'if i >? 1 { rows.push([]); continue }',
    'let f = ($capture @rows) => { rows.push([]) }; f()',
    'if i >? 1 { defer shrink(@rows) }', 'row = []',
    'loop @r in rows { r.clear() }', 'shrink(@rows)',
    'if i >? 1 { n += 1 }',
])
def test_previous_row(tmp_path, compiler, change):
    rejected(compiler, tmp_path, f'''
shrink = (@table:array<array<int>>) => {{ loop @r in table {{ r.clear() }} }}
make = (m:int n:int) => {{
    if m <? 0 or n <? 0 return
    let rows = [fill(0 n+1)]
    loop i in [1..m] {{
        let above = rows[i-1]
        printl(above[n])
        let row = [i]
        loop j in [1..n] {{ row.push(j) }}
        {change}
        rows.push(row)
    }}
}}
make(3 2)
''', 'cannot prove index is in bounds')
