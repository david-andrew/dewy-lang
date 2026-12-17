"""facts_capture copies key membership only from an unchanged identity push."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('change', [
    'd.clear()', 'd = []', 'let ref = @d; ref.clear()', 'erase(@d)', 'later(keys @d)',
    'let f = @erase; f(@d)', 'let f = ($capture @d) => { d.clear() }; f()',
    'let copy = d; copy.clear(); d = copy', 'let other:Table = []; [d other] = [other d]',
    'let maps = [d]; loop @m in maps { m.clear() }; d = maps[0]',
    'let maps:array<Table> = [[]]; maps.extend(maps); d = maps[1]',
    'defer erase(@d)', 'global', 'other', 'empty', 'inclusive', 'transformed',
    'keys.push(99)', 'keys = [99]', 'keys.extend([99])', 'loop @k in keys { k = 99 }',
    'let a = @keys; a.push(99)', 'inject(@keys)', 'late(d @keys)',
    'let f = @inject; f(@keys)', 'let f = ($capture @keys) => { keys.push(99) }; f()',
    'defer inject(@keys)', 'let copy = keys; copy.push(99); keys = copy',
    'let extra = [99]; [keys extra] = [extra keys]', 'keys.push(99); keys.extend(keys)',
    'if not keys.is_empty { keys[0] = 99 }',
])
def test_identity_snapshot(compiler, tmp_path, change):
    table, value, receiver = 'let d = input', 'k', 'd'
    if change == 'global':
        table, change = 'd = input', 'mutate()'
    elif change == 'other':
        change, receiver = 'let other:Table = []', 'other'
    elif change == 'empty':
        change = 'let xs:array<int> = []; keys.push(xs.get(0) ?? 99)'
    elif change == 'inclusive':
        change = 'if keys.length <=? 1 { d.clear() }'
    elif change == 'transformed':
        value, change = 'k+1', ''
    if change.startswith('defer '):
        change = 'if input.length >=? 0 { ' + change + ' }'
    rejected(compiler, tmp_path, f'''
Table:type = dict<int int>
let d:Table = []
mutate = ():>void => {{ d.clear() }}
erase = (@v:Table):>void => {{ v.clear() }}
later = (_:array<int> @v:Table):>void => {{ erase(@v) }}
inject = (@v:array<int>):>void => {{ v.push(99) }}
late = (_:Table @v:array<int>):>void => {{ inject(@v) }}
read = (input:Table) => {{
    {table}
    let keys = [loop k in d.keys {value}]
    {change}
    keys.sort()
    loop k in keys {{ printl({receiver}[k]) }}
}}
read([3 -> 5])
''', 'cannot prove the key is in the dictionary')
