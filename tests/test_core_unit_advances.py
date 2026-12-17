"""facts_capture needs exactly one advance and one test or push per iteration."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SCAN = '''advance = (data:array<int> amount:int) => {
    let xs = data
    let step = amount
    if xs.is_empty or step <=? 0 return
    let i = 0
    # write
    loop xs[i] <? 0 {
        i += 1
        if i =? min(step xs.length) return
    }
    printl(xs[i])
}
advance([-1 0] 2)
'''
TABLE = '''make = (s:string) => {
    let table = [0]
    let j = 1
    loop j <? s.length {
        j += 1
        table.push(0)
        # body
    }
    table
}
peek = (input:string j:int) => {
    let s = input
    let result = make(s)
    # write
    if 0 <? j <? s.length { printl(result[j - 1]) }
}
peek("abc" 2)
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad', [
    ('i', 'int', '-1'), ('xs', 'array<int>', '[]'), ('step', 'int', '0'),
])
def test_changed_limit(compiler, tmp_path, name, ty, bad, write):
    rejected(compiler, tmp_path, mutation(SCAN, name, ty, bad, write), 'xs[i]')


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,site', [
    ('table', 'array<int>', '[0]', '# body'), ('j', 'int', '10', '# body'),
    ('result', 'array<int>', '[0]', '# write'), ('s', 'string', '"abcdef"', '# write'),
])
def test_changed_table(compiler, tmp_path, name, ty, bad, site, write):
    rejected(compiler, tmp_path, mutation(TABLE, name, ty, bad, write, site), 'result[j - 1]')


@pytest.mark.parametrize('old,new', [
    ('xs.is_empty or ', ''), ('step <=? 0', 'step <? 0'), ('min(', 'max('),
    ('i += 1', 'i += 2'), ('i += 1', 'i += 1; continue'),
    ('i += 1', 'i += 1; xs.clear()'), ('i += 1', 'i += 1; step = 0'),
    ('i =? min', 'i >? min'), ('i =? min', 'i+1 =? min'),
    ('i = 0', 'i = 1'), ('xs.length)', 'xs.length+1)'),
    ('xs.length) return', 'xs.length) break'),
])
def test_missed_limit(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SCAN.replace(old, new), 'xs[i]')


@pytest.mark.parametrize('old,new', [
    ('j = 1', 'j = 2'), ('j += 1', 'j += 2'), ('j += 1', 'j += 1; continue'),
    ('j <? s.length', 'j+1 <? s.length'), ('j <? s.length', 'j <? s.length-1'),
    ('table.push(0)', 'if j >? 2 { table.push(0) }'), ('# body', 'table.pop();'),
    ('# body', 'break'), ('# body', 's = ""'), ('# body', 'table.clear()'),
    ('result[j - 1]', 'result[j + 1]'), ('0 <? j', '0 <=? j'),
])
def test_missed_push(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, TABLE.replace(old, new), 'result[')
