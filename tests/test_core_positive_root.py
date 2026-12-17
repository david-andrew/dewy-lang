"""facts_capture keeps positivity only for exact, captured square-root inputs."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


PEEK = '''peek = (data:array<int>) => {
    let xs = data
    if xs.is_empty return
    let n = xs.length
    # before
    let size = int(sqrt(float64(n)))
    # after
    printl(xs[min(size n) - 1])
}
peek([9 8])
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,where', [
    ('n', 'int64', '0', '# before'), ('size', 'int', '0', '# after'),
    ('xs', 'array<int>', '[]', '# after'),
])
def test_stale_root(compiler, tmp_path, name, ty, bad, where, write):
    rejected(compiler, tmp_path, mutation(PEEK, name, ty, bad, write, where), 'xs[min(size n) - 1]')


@pytest.mark.parametrize('old,new', [
    ('if xs.is_empty return', ''), ('float64(n)', 'float64(n-1)'),
    ('float64(n)', 'float64(n) / 10'), ('sqrt', 'log'), (' - 1]', ' - 2]'),
    ('# after', 'xs.clear()'), ('min(size n) - 1', 'min(size n)'),
])
def test_zero_possible(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, PEEK.replace(old, new), 'xs[')
