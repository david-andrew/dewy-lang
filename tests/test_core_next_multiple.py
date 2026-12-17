"""facts_arith and facts_numeric need the very same positive divisor.
facts_compare checks that the translated allocation covers the endpoint.
"""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


MARK = '''mark = (start:int end_:int amount:int) => {
    let lo = start
    let hi = end_
    let step = amount
    if lo <? 0 or hi <? lo or step <=? 0 return
    let flags = fill(true hi - lo + 1)
    let t = (lo // step)*step
    # before
    if t <? lo { t += step }
    # after
    loop i in [t, t+step..hi] { flags[i - lo] = false }
    printl(flags)
}
mark(6 11 4)
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,site', [
    ('lo', 'int', '9', '# after'), ('hi', 'int', '40', '# after'),
    ('step', 'int', '1', '# before'), ('t', 'int', '0', '# after'),
    ('flags', 'array<bool>', '[]', '# after'),
])
def test_changed_operand(compiler, tmp_path, name, ty, bad, site, write):
    rejected(compiler, tmp_path, mutation(MARK, name, ty, bad, write, site), 'flags[i - lo]')


@pytest.mark.parametrize('old,new', [
    ('+ 1)', ')'), ('+ 1)', '+ 0)'), ('..hi]', '..hi+1]'), ('t+step..hi', 't-step..0'),
    ('t += step', 't += 1'), ('// step', '% step'), ('// step', '// (step+1)'),
    ('*step', '*(step-1)'), ('lo //', '(lo-1) //'), ('i - lo', 'i - lo - 1'),
    ('i - lo', 'i - lo + 1'), ('hi - lo', 'hi - lo - 1'),
    ('t <? lo', 't+1 <? lo'), ('# after', 'flags.clear()'),
])
def test_wrong_multiple_or_extent(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, MARK.replace(old, new), 'flags[')
