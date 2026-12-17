"""facts_capture checks base, step, prior, trip count and returned array."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CODES = '''codes = (n:int):>array<int> => {
    if n <=? 0 return [0]
    let prior = codes(n-1)
    let size = 1 << n
    let out:array<int> = []
    # write
    loop i in [0..size//2) { out.push(prior[i]) }
    out.extend(out)
    # exit
    out
}
printl(codes(3))
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,site', [
    ('prior', 'array<int>', '[0]', '# write'), ('size', 'int', '10', '# write'),
    ('out', 'array<int>', '[0]', '# exit'),
])
def test_changed_recurrence(compiler, tmp_path, name, ty, bad, site, write):
    rejected(compiler, tmp_path, mutation(CODES, name, ty, bad, write, site), 'prior[i]')


@pytest.mark.parametrize('old,new', [
    ('return [0]', 'return []'), ('n <=? 0', 'n <=? 1'),
    ('n-1', 'n-2'), ('1 << n', '2 << n'), ('size//2)', 'size//2]'),
    ('size//2', 'size//2+1'), ('[0..', '[1..'), ('prior[i]', 'prior[i+1]'),
    ('out.extend(out)', ''), ('out.extend(out)', 'out.extend(prior)'),
    ('out.extend(out)', 'if n >? 1 { out.extend(out) }'),
    ('# exit', 'out.clear()'), ('# exit', 'out.pop();'),
    ('# write', 'prior.clear()'), ('# write', 'n = n + 1; size = 1 << n'),
    ('out.push', 'if i =? 0 { continue }; out.push'),
    ('out.push', 'if i =? 1 { return [0] }; out.push'),
    ('# exit\n    out', '# exit\n    prior'),
])
def test_incomplete_induction(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, CODES.replace(old, new), 'prior[')
