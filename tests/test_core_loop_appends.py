"""facts_capture and facts_pushes require complete, non-speculative loop evidence."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


POSITIVE = '''parts = (n:int) => {
    let steps:array<int> = []
    let j = 2
    loop j <=? n {
        # counter
        steps.push(j)
        # body
        j += 1
    }
    # write
    loop step in steps { printl(n // step) }
}
parts(5)
'''
CHAIN = '''collect = (items:array<int>) => {
    let xs = items
    if xs.length <=? 1 return
    # source
    let acc:array<int> = []
    loop x in xs {
        loop acc.length >=? 2 and acc[end] >? x { acc.pop(); }
        acc.push(x)
    }
    # write
    printl(acc[..end))
}
collect([3 2 1])
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('source,subject,ty,bad,site', [
    (POSITIVE, 'j', 'int', '0', '# counter'),
    (POSITIVE, 'steps', 'array<int>', '[0]', '# body'),
    (POSITIVE, 'steps', 'array<int>', '[0]', '# write'),
    (CHAIN, 'xs', 'array<int>', '[]', '# source'),
    (CHAIN, 'acc', 'array<int>', '[]', '# write'),
], ids=['counter', 'during', 'after', 'source', 'result'])
def test_stale(compiler, tmp_path, write, source, subject, ty, bad, site):
    rejected(compiler, tmp_path, mutation(source, subject, ty, bad, write, site),
             'step not=? 0' if source == POSITIVE else 'acc.length - 1')


@pytest.mark.parametrize('old,new', [
    ('= []', '= [0]'), ('= 2', '= 0'), ('# body', 'if j =? 4 { steps.push(0) }'),
    ('# body', 'steps.extend([0])'), ('# body', 'loop @w in steps { w = 0 }'),
    ('j += 1', 'j -= 1'), ('j += 1', 'if j >? 3 { j = 0 } else { j += 1 }'),
    ('steps.push(j)', 'steps.push(n - j)'), ('# write', 'steps.push(0)'),
    ('# write', 'if not steps.is_empty { steps[0] = 0 }'),
])
def test_zero(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, POSITIVE.replace(old, new), 'step not=? 0')


@pytest.mark.parametrize('old,new', [
    ('if xs.length <=? 1 return', ''), ('xs.length <=? 1', 'xs.length <? 0'),
    ('acc.push(x)', 'if x >? 0 { acc.push(x) }'),
    ('acc.push(x)', 'if x >? 0 continue\n        acc.push(x)'),
    ('acc.push(x)', 'if x >? 0 break\n        acc.push(x)'),
    ('acc.push(x)', 'defer acc.clear()\n        acc.push(x)'),
    ('acc.push(x)', 'acc.push(x)\n        acc.clear()'),
    ('acc.push(x)', 'acc.push(x)\n        acc.pop();'),
    ('[..end)', '[..end+1]'),
])
def test_empty(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, CHAIN.replace(old, new), 'acc.length')
