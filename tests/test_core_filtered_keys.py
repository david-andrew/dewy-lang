"""facts_maps keeps dictionary evidence only across key-preserving writes."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CHECK = '''check = (keys:array<int> data:dict<int int>) => {
    let xs = keys
    let counts = data
    loop x in xs {
        if x not in? counts return
        counts[x] += 1
        # inner
    }
    # write
    loop x in xs { counts[x] -= 1 }
}
check([4 5] [4 -> 0])
'''
QUEUE = '''show = (data:dict<int int>) => {
    let xs = data
    let counts = [loop k in xs.keys k -> 0]
    let queue:array<int> = []
    # before
    loop [k v] in counts { if v =? 0 { queue.push(k) } }
    # write
    loop k in queue { printl(xs[k]) }
}
show([5 -> 8])
'''
MISSING = 'cannot prove the key is in the dictionary'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('source,site,name,ty,bad', [
    (CHECK, '# write', 'xs', 'array<int>', '[8]'),
    (CHECK, '# write', 'counts', 'dict<int int>', '[12 -> 1]'),
    (CHECK, '# inner', 'counts', 'dict<int int>', '[12 -> 1]'),
    (QUEUE, '# before', 'counts', 'dict<int int>', '[8 -> 0]'),
    (QUEUE, '# write', 'xs', 'dict<int int>', '[12 -> 1]'),
    (QUEUE, '# write', 'queue', 'array<int>', '[8]'),
])
def test_changed_inputs(compiler, tmp_path, source, site, name, ty, bad, write):
    rejected(compiler, tmp_path, mutation(source, name, ty, bad, write, site), MISSING)


@pytest.mark.parametrize('old,new', [
    ('return', 'break'), ('return', 'continue'), ('# inner', 'counts.clear()'),
    ('# write', 'xs.push(9)'), ('# write', 'counts.clear()'),
    ('# write', 'if not xs.is_empty { xs[0] = 9 }'), ('# inner', 'counts.pop(x)'),
    ('if x not in? counts return', 'if x not in? counts { continue }'),
])
def test_incomplete(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, CHECK.replace(old, new), MISSING)


@pytest.mark.parametrize('old,new', [
    ('k -> 0', 'k+1 -> 0'), ('xs.keys', 'xs.values'),
    ('# before', 'counts[8] = 0'), ('push(k)', 'push(v)'),
    ('push(k)', 'push(k); queue.push(0)'), ('# write', 'queue.push(8)'),
    ('# write', 'xs.clear()'), ('# before', 'queue.push(9)'),
    ('# write', 'loop @entry in queue { entry = 8 }'),
    ('# write', 'queue.extend([8])'), ('# write', 'xs = []'),
])
def test_unrelated(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, QUEUE.replace(old, new), MISSING)
