"""facts_slice_prep and facts_loops validate carried string indexes."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CYCLE = '''cycle = (text:string n:int) => {
    let key = text
    if key.is_empty return
    let i = 0
    loop j in [0..n) {
        printl(key[i])
        i += 1
        if i =? key.length { i = 0 }
        # write
    }
}
cycle("ab" 4)
'''
WALK = '''walk = (text:string) => {
    let s = text
    if s.is_empty return
    let table = fill(0 s.length)
    let j = 0
    loop c in s {
        if c =? s[j] {
            if j =? s.length - 1 return
            j += 1
        } else if j >? 0 { j = table[j - 1] }
        # write
    }
}
walk("xyxy")
'''


@pytest.mark.parametrize('src,key,ty,bad,read', [
    (CYCLE, 'key', 'string', '""', 'key[i]'), (CYCLE, 'i', 'int', '2', 'key[i]'),
    (WALK, 's', 'string', '""', 's[j]'), (WALK, 'j', 'int', '4', 's[j]'),
    (WALK, 'table', 'array<int>', '[4 4 4 4]', 's[j]'),
], ids=['key', 'cycle', 'text', 'fallback', 'table'])
@pytest.mark.parametrize('write', WRITES)
def test_mutation(compiler, tmp_path, src, key, ty, bad, read, write):
    rejected(compiler, tmp_path, mutation(src, key, ty, bad, write), read)


@pytest.mark.parametrize('old,new', [
    ('if key.is_empty return', ''), ('let i = 0', 'let i = -1'), ('i += 1', 'i += 2'),
    ('i =? key.length', 'i >? key.length'), ('i =? key.length', 'i =? n'),
    ('i = 0 }', 'i = 1 }'), ('i = 0 }', 'i = key.length }'),
    ('i = 0 }', 'continue }'), ('# write', 'if j >? 0 { i = -1; continue }'),
    ('key[i]', 'key[i+1]'), ('i += 1', 'i -= 1'),
])
def test_incorrect_reset(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, CYCLE.replace(old, new), 'key[')


@pytest.mark.parametrize('old,new', [
    ('s.length - 1', 's.length'), ('s.length - 1', 's.length - 2'),
    ('fill(0', 'fill(5'), ('j += 1', 'j += 2'),
    ('j = table[j - 1]', 'j = s.length'), ('j = table[j - 1]', 'j = -1'),
    ('# write', 'table[0] = 4'), ('# write', 'loop @e in table { e = 4 }'),
    ('# write', 'if j >? 0 { j = 4; continue }'),
])
def test_invalid_link(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, WALK.replace(old, new), 's[j]')
