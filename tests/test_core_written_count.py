"""facts_loops proves a counter induction for mutable outputs in facts_slice_prep."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


FILL = (Path(__file__).parent / 'cases/provergaps23/written.dewy').read_text()


@pytest.mark.parametrize('subject,ty,bad,site', [
    ('i', 'int', '999999', '        j += 2'),
    ('dst', 'array<uint8>', '[]', '    dst[..n)'),
    ('n', 'int64', '999999', '    dst[..n)'),
])
@pytest.mark.parametrize('write', WRITES)
def test_changed_count(compiler, tmp_path, subject, ty, bad, site, write):
    src = FILL.replace(site, '    # write\n' + site)
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write), 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('i += 1', 'i += 2'),
    ('i += 1', 'i += 1; if j =? 1 { i += 1; break }'),
    ('i += 1', 'i += 1; if j =? 1 { i += 1; j += 2; continue }'),
    ('i += 1', 'i += 1; dst = []'),
    ('i += 1', 'i += 1; let ref = @dst; ref = []'),
    ('i += 1', 'i += 1; if j =? 1 return 999999'),
    ('    i\n}', '    dst = []; i\n}'),
    ('    i\n}', '    defer clear(@dst)\n    i\n}'),
    ('    dst[..n)', '    dst[..n]'),
    ('let i = 0', 'let i = 1'),
])
def test_not_a_prefix(compiler, tmp_path, old, new):
    src = 'clear = (@a:array<uint8>) => { a = [] }\n' + FILL.replace(old, new)
    rejected(compiler, tmp_path, src, 'in bounds')
