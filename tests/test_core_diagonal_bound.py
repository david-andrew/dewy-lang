"""facts_maps and facts_capture require full sweeps and private, monotone stores."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


SOURCE = '''Table:type = dict<int int>
let v:Table = []
mutate = ():>void => { v[2] = 0 }
erase = (@a:Table):>void => { a[2] = 0 }
later = (_:int @a:Table):>void => { erase(@a) }
reset = (@n:int):>void => { n = 0 }
right = (v:Table k:int r:int):>bool => {
    if k =? -r return true
    if k =? r return false
    (v.get(k-1) ?? -1) <? (v.get(k+1) ?? -1)
}
walk = (b:array<int>):>int => {
    let v:Table = [1 -> 0]
    let total = 0
    loop r in [0..b.length+b.length] {
        let k:int = -r
        loop k <=? r {
            let x = if right(v k r) (v.get(k+1) ?? 0) else (v.get(k-1) ?? 0)+1
            let y = x-k
            if y <? b.length { total += b[y] }
            v[k] = x
            k += 2
        }
    }
    total
}
printl(walk([1 2 3]))
'''


def check(compiler, tmp_path, source):
    path = tmp_path / 'walk.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    return result.returncode, result.stdout + result.stderr


@pytest.mark.parametrize('condition', ['right(v k r)', 'k <? r', 'k not=? r'])
def test_sweep(compiler, tmp_path, condition):
    status, text = check(compiler, tmp_path, SOURCE.replace('right(v k r)', condition))
    assert status == 0, text


@pytest.mark.parametrize('write', [
    'v[2] = 0', 'v.clear()', 'let old = v.pop(2)', 'v = [2 -> 0]',
    'erase(@v)', 'later(k @v)', 'let a = @v; a[2] = 0',
    'let f = @erase; f(@v)', 'let f = ($capture @v) => { v[2] = 0 }; f()',
    'defer erase(@v)', 'let copy = v; copy[2] = 0; v = copy',
    'let other:Table = [2 -> 0]; [v other] = [other v]',
    'let tables = [v]; loop @t in tables { erase(@t) }; v = tables[0]',
    'let tables:array<Table> = [[2 -> 0]]; tables.extend(tables); v = tables[1]',
    'if k =? 2 { k += 2; continue }', 'if k =? 2 break',
    'x = 0', 'if k >? 0 { x -= 1 }', 'reset(@x)', 'let f = @reset; f(@x)',
    'let f = ($capture @x) => { x = 0 }; f()', 'defer reset(@x)',
    'let zero = 0; [x zero] = [zero x]', 'k += 2', 'reset(@k)',
])
def test_sweep_write(compiler, tmp_path, write):
    source = SOURCE.replace('v[k] = x', write + '\n            v[k] = x')
    status, text = check(compiler, tmp_path, source)
    assert status != 0 and 'cannot prove index' in text and 'b[y]' in text, text


@pytest.mark.parametrize('old,new', [
    ('let v:Table = [1 -> 0]', 'v = [1 -> 0]; mutate()'),
    ('let v:Table = [1 -> 0]', 'let v:Table = [1 -> -1]'),
    ('[0..', '[2..'), ('[0..', '[0, 2..'), ('= -r\n', '= 0\n'),
    ('k <=? r', 'k <? r'), ('k += 2', 'k += 4'), ('k += 2', 'k += 1'),
    ('v[k] = x', 'if k not=? 2 { v[k] = x }'), ('v[k] = x', 'v[k+1] = x'),
    ('v[k] = x', 'v[k] = 0'), ('v[k] = x', 'v.insert_if_absent(k x);'),
    ('return false', 'return true'), ('k =? r return', 'k =? r+1 return'),
    ('right(v k r)', 'right(v r k)'), ('right(v k r)', 'k <=? r'),
    ('get(k+1) ?? 0', 'get(k+3) ?? 0'), ('get(k-1) ?? 0', 'get(k-2) ?? 0'),
    ('get(k+1) ?? 0', 'get(k+1) ?? -1'), ('?? 0)+1', '?? 0)+0'),
    ('y <? b.length', 'y <=? b.length'),
    ('if y <? b.length { total += b[y] }', 'if b.is_empty { total += b[y] }'),
])
def test_sweep_premises(compiler, tmp_path, old, new):
    assert old in SOURCE
    source = SOURCE.replace(old, new)
    if new.endswith('mutate()'):
        source = source.replace('v[k] = x', 'v[k] = x; mutate()')
    status, text = check(compiler, tmp_path, source)
    error = 'index is not in bounds' if 'b.is_empty' in new else 'cannot prove index'
    assert status != 0 and error in text and 'b[y]' in text, text
