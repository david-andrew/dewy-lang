"""A tuple slot a callee keeps below its argument's length bounds the caller's slice."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps25/callee_size_loop.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad', [('b', 'array<uint8>', '[]'), ('size', 'int64', '5')])
def test_stale_size(compiler, tmp_path, name, ty, bad, write):
    if name == 'size' and write == 'global':
        pytest.skip('a destructured local has no global form')
    rejected(compiler, tmp_path, mutation(SOURCE, name, ty, bad, write), 'b[size..]')


@pytest.mark.parametrize('old,new', [
    ('return (int32(p0) 1)', 'return (int32(p0) 2)'),
    ('* 64 + int32(p[1] and 0x3F) 2)', '* 64 + int32(p[1] and 0x3F) 3)'),
    ('return (0 0)', 'return (0 1)'),
    ('decode(b)', 'decode(input)'),
])
def test_bad_size(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'b[size..]')
