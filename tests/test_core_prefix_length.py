"""facts_capture bounds only the verbatim prefix, using the evaluated value."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = '''suffix = (input:string b:string) => {
    let prefix = input
    let xs = fill(0 "{prefix}{b}".length)
    # write
    printl(xs[prefix.length..])
}
suffix("prefix" "́")
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad', [('prefix', 'string', '"long"'), ('xs', 'array<int>', '[]')])
def test_stale_prefix(compiler, tmp_path, name, ty, bad, write):
    rejected(compiler, tmp_path, mutation(SOURCE, name, ty, bad, write), 'xs[prefix.length..]')


@pytest.mark.parametrize('old,new', [
    ('prefix.length', 'prefix.length + b.length'), ('prefix.length', 'prefix.length + 1'),
    ('{prefix}{b}', '{b}{prefix}'), ('{prefix}{b}', '{b}{b}'),
    ('# write', 'xs.clear()'), ('prefix.length..', 'prefix.length'),
])
def test_unproved(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'xs[')


def test_changed_during_format(compiler, tmp_path):
    replace = 'change = (@prefix:string) => { prefix = "long"; "" }\n'
    rejected(compiler, tmp_path, replace + SOURCE.replace('{b}', '{change(@prefix)}'), 'xs[prefix.length..]')
