"""Result shapes, field equalities, dictionary backedges and scoring calls use value snapshots."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


# Every write changes the length from one to two. With the write omitted all
# four consumers below must prove their assertions or indexed assignment.
WRITES = {
    'borrow': 'grow(@xs)',
    'private_capture': '''let copy = xs
        let change = ($capture copy):>array<int> => { copy.push(2); copy }
        xs = change()''',
    'shared_capture': '''let copy = xs
        let change = ($capture @copy):>void => { copy.push(2) }
        change()
        xs = copy''',
    'function_value': '''let change:<(@a:array<int>):>void> = @grow
        change(@xs)''',
    'unpack': '''let other = 0
        let both:array<int> = [1 2]
        [xs other] = [both 1]''',
    'callee': 'set_two()',
    'defer': 'defer { xs.push(2) }',
    'place_loop': '''let copies:array<array<int>> = [[1 2]]
        loop @copy in copies { xs = copy }''',
    'copy_between_writes': '''xs = [7]
        let copy = xs
        xs = copy
        xs.push(8)''',
    'self_extend': 'xs.extend(xs)',
    'later_argument': 'append_value(xs.length @xs)',
    'global_call': 'let ignored = read_score()',
}

COMMON = '''
let xs:array<int> = [1]
grow = (@a:array<int>):>void => { a.push(2) }
set_two = ():>void => { xs = [1 2] }
append_value = (x:int @a:array<int>):>void => { a.push(x) }
read_score = ():>int => { xs.push(2); 0 }
'''

SHAPE = '''
Empty:type = type of error
Missing:type = type of error
pick = (m:array<float64 length=[n n]> choice:int):>array<float64 length=[n n]> | Empty | Missing => {
    if choice =? 0 return Empty
    if choice =? 2 return Missing
    m
}
main = (argv:array<string>) => {
    let m = eye(1)
    let result = pick(m argv.length) or_throw
    xs = [1]
    change()
    $assert result.length[0] =? xs.length
}
'''

FIELD = '''
Size:type = [order:int64]
pack = (m:array<float64 length=[n n]>):>Size => Size[n]
main = () => {
    let result = pack(eye(1))
    xs = [1]
    change()
    $assert result.order =? xs.length
}
'''

COUNTER = '''
visit = (entries:dict<int int>):>void => {
    let items:array<int> = [1]
    let current:int64 = 1
    loop [_ value] in entries {
        $assert current <=? 1
        if value =? 0 continue
        items = [1]
        WRITE_ITEMS
        current = items.length
    }
}
main = () => visit([0->1 1->1])
'''

SLOT = '''
Unit:type = [points:int]
Board:type = [units:array<Unit>]
score = (b:Board):>int => {
    let sum = 0
    loop u in b.units { sum += u.points }
    sum
}
key = ():>int => { change(); 0 }
choices = (b:Board):>dict<int int> => [key()->score(b)]
visit = (@b:Board):>void => {
    xs = [1]
    if xs.length >=? b.units.length return
    let options = choices(b)
    let total = 0
    loop [_ points] in options { total += points }
    b.units[xs.length].points = total
}
main = () => { let board = Board[[Unit[1] Unit[2]]]; visit(@board) }
'''


@pytest.mark.parametrize('program,obligation', [
    (SHAPE, '$assert result.length'),
    (FIELD, '$assert result.order'),
    (COUNTER, '$assert current'),
    (SLOT, 'b.units[xs.length].points ='),
], ids=['shape', 'field', 'counter', 'slot'])
@pytest.mark.parametrize('path', ['unchanged', *WRITES])
def test_snapshot_write(compiler, tmp_path, program, obligation, path):
    source = tmp_path / 'snapshot.dewy'
    change = WRITES.get(path, '')
    if program == COUNTER:
        # Mutate the state feeding the next trip. A deferred write runs when
        # its helper returns. The two global helpers replace or grow xs.
        write_items = change.replace('xs', 'items')
        if path in ('callee', 'global_call', 'defer'):
            write_items = 'xs = items\n        change()\n        items = xs'
        program = program.replace('WRITE_ITEMS', write_items)
    source.write_text(COMMON + 'change = ():>void => {\n' + change + '\n}\n' + program)
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0, source.read_text()
        assert obligation in result.stderr and 'error: cannot prove' in result.stderr, result.stderr


@pytest.mark.parametrize('side,index', [(0, '0'), (2, 'result.length[0]')], ids=['empty', 'inclusive'])
def test_shape_endpoint(compiler, tmp_path, side, index):
    source = tmp_path / 'shape.dewy'
    source.write_text(SHAPE[:SHAPE.index('main =')] + f'''
main = (argv:array<string>) => {{
    let result = pick(eye({side}) argv.length) or_throw
    printl(result[{index} 0])
}}
''')
    run = subprocess.run([compiler, 'check', source], text=True, capture_output=True, timeout=patience(30))
    assert run.returncode != 0 and 'error:' in run.stderr and 'result[' in run.stderr
    assert 'bounds' in run.stderr or 'array shape/index contract' in run.stderr


@pytest.mark.parametrize('side,index', [(0, '0'), (2, 'result.order')], ids=['empty', 'inclusive'])
def test_constructor_endpoint(compiler, tmp_path, side, index):
    source = tmp_path / 'field.dewy'
    source.write_text(FIELD[:FIELD.index('main =')] + f'''
main = () => {{
    let result = pack(eye({side}))
    let row = fill(0 result.order)
    printl(row[{index}])
}}
''')
    run = subprocess.run([compiler, 'check', source], text=True, capture_output=True, timeout=patience(30))
    assert run.returncode != 0 and 'bounds' in run.stderr and 'printl(row[' in run.stderr, run.stderr
