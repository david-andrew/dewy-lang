"""facts_pushes certifies a row progression; facts_capture checks actual cell identities."""
import re
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience


BODY = '''Cost:type = [gap:int]
Row:type = array<int>
Table:type = array<Row>
let rows:Table = []
let row:Row = []
let top:Row = []
let step = Cost[0]
change = (@r:Row) => { r = [99] }
later = (_:int @r:Row) => change(@r)
reset = (@a:Table) => { a = [[0] [99]] }
late = (_:int @a:Table) => reset(@a)
shift = (@c:Cost) => { c.gap += 1 }
lend = (_:int @c:Cost) => shift(@c)
mutate = ():>void => { rows = [[0] [99]]; row = [99]; top = [99]; step.gap += 1 }
walk = (s:string t:string cost:Cost) => {
    let m = s.length
    let n = t.length
    let step = cost
    let rows:Table = []
    let top:Row = []
    loop j in [0..n] { top.push(j*step.gap) }
    # seed
    rows.push(top)
    loop i in [1..m] {
        let row = [i*step.gap]
        loop j in [1..n] { row.push(j) }
        # inside
        rows.push(row)
    }
    # after
    let i = m
    let j = n
    if i <=? 0 or i >=? rows.length return
    if j >=? rows[i].length or j >=? rows[i-1].length return
    let cell = rows[i][j]
    # read
    if cell not=? rows[i-1][j]+step.gap { $assert j >? 0 }
}
walk("a" "" Cost[-3])
'''


def test_progression(compiler, tmp_path):
    path = tmp_path / 'progression.dewy'
    path.write_text(BODY)
    subprocess.run([compiler, 'check', path], timeout=patience(30), check=True)


@pytest.mark.parametrize('location', ['seed', 'inside'])
@pytest.mark.parametrize('write', [
    'r = [99]', 'let p = @r; p = [99]', 'change(@r)', 'later(n @r)',
    'let f = @change; f(@r)', 'let f = ($capture @r) => { r = [99] }; f()',
    'if n >=? 0 { defer change(@r) }', 'loop @x in r { x = 99 }',
    'let other = [99]; [r other] = [other r]',
    'let copy = r; copy = [99]; r = copy', 'r = [99]; r.extend(r)',
    'r.clear()', 'global',
])
def test_row_replacement(compiler, tmp_path, location, write):
    name = 'row' if location == 'inside' else 'top'
    code = BODY
    if write == 'global':
        decl = 'let row = [i*step.gap]' if location == 'inside' else 'let top:Row = []'
        code = code.replace('    ' + decl, '    ' + name + ' =' + decl.split('=')[1])
        write = 'mutate()'
    code = code.replace('# ' + location, re.sub(r'\br\b', name, write))
    rejected(compiler, tmp_path, code, 'cannot prove assertion')


@pytest.mark.parametrize('write', [
    'rows = [[0] [99]]', 'let p = @rows; reset(@p)', 'reset(@rows)', 'late(n @rows)',
    'let f = @reset; f(@rows)', 'let f = ($capture @rows) => { rows.reverse() }; f()',
    'if n >=? 0 { defer reset(@rows) }', 'loop @r in rows { r = [99] }',
    'let other:Table = [[0] [99]]; [rows other] = [other rows]',
    'let copy = rows; copy.reverse(); rows = copy', 'rows.extend(rows)', 'rows.reverse()',
    'rows[0] = [99]', 'if rows[0].length >? 0 { rows[0][0] = 99 }', 'global table',
    'step.gap += 1', 'let p = @step; shift(@p)', 'shift(@step)', 'lend(n @step)',
    'let f = @shift; f(@step)', 'let f = ($capture @step) => { step.gap += 1 }; f()',
    'if n >=? 0 { defer shift(@step) }', 'let a = [step]; loop @v in a { shift(@v) }; step = a[0]',
    'let other = Cost[1]; [step other] = [other step]', 'let copy = step; shift(@copy); step = copy',
    'let a = [step]; a.extend(a); shift(@a[1]); step = a[1]', 'global step',
])
def test_table_or_stride_replacement(compiler, tmp_path, write):
    code = BODY
    if write == 'global table':
        code = code.replace('    let rows:Table = []', '    rows = []')
        write = 'mutate()'
    elif write == 'global step':
        code = code.replace('    let step = cost', '    step = cost')
        write = 'mutate()'
    rejected(compiler, tmp_path, code.replace('# after', write), 'assertion')


@pytest.mark.parametrize('old,new', [
    ('[0..n]', '[1..n]'), ('[0..n]', '[0..n)'), ('[1..m]', '[0..m]'),
    ('[1..m]', '[2..m]'), ('[1..m]', '[1, 3..m]'),
    ('j*step.gap', 'j*step.gap+1'), ('i*step.gap', '(i+1)*step.gap'),
    ('# seed', 'rows.push([1])'), ('# seed', 'top[0] = 2'),
    ('# seed', 'top.reverse()'), ('# seed', 'if top.length >? 0 { let p = @top[0]; p = 2 }'), ('# inside', 'if i =? 1 continue'),
    ('# inside', 'rows.push([99])'), ('# inside', 'step.gap += 1'),
    ('# inside', 'shift(@step)'), ('# inside', 'if i =? 1 { defer shift(@step) }'),
    ('# inside', 'let p = @row[0]; p = 99'),
    ('# inside', 'let f = ($capture @step) => { step.gap += 1 }; f()'),
    ('# inside', 'row[0] = 9'), ('# inside', 'row.reverse()'),
    ('# inside', 'if i =? 1 { rows[0] = [99] }'),
    ('# read', 'cell += 1'), ('# read', 'step.gap += 1'),
    ('# read', 'rows[i-1][j] = 99'), ('cell not=? rows[i-1]', 'cell not=? rows[i]'),
    ('+step.gap', '+step.gap+1'), ('+step.gap', '+n'),
    ('cell not=?', 'cell =?'), ('j >? 0', 'j >? 1'),
])
def test_progression_shape(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, BODY.replace(old, new), 'cannot prove assertion')
