"""A flag a branch sets keeps the refuted condition of the path that left it alone."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps25/flag_length.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad', [('failed', 'bool', 'false'), ('s', 'array<uint8>', '[]')])
def test_stale_flag(compiler, tmp_path, name, ty, bad, write):
    if name == 's' and write == 'global':
        pytest.skip('a parameter has no global form')
    rejected(compiler, tmp_path, mutation(SOURCE, name, ty, bad, write), 's[0]')


@pytest.mark.parametrize('old,new,error', [
    ('            failed = true\n', '            failed = false\n', 's[0]'),
    ('if not failed and s.length =? 0', 'if not failed and chunk.length =? 0', 's[0]'),
    ('if not failed and s.length =? 0', 'if not failed and s.length =? 1', 's[0]'),
    ('if not failed and s.length =? 0', 'if failed and s.length =? 0', 's[0]'),
    ('if not failed {\n', 'if failed {\n', 's[0]'),
    ('if s.length =? 0 { empty = true }', 'if s.length =? 1 { empty = true }', 's[0]'),
    ('if s.length =? 0 { empty = true }', 'if s.length =? 0 { empty = false }', 's[0]'),
    ('if s.length =? 0 { empty = true }', 'if s.length =? 0 { empty = true }\n    empty = false', 's[0]'),
])
def test_bad_flag(compiler, tmp_path, old, new, error):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), error)
