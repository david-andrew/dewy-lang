"""facts_elements checks the surviving length on every backedge."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps20/shrink.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_shrinking_too_fast(compiler, tmp_path, write):
    src = SOURCE.replace('clean = (chunks:array<string>) => {', '''clean = (data:array<string>) => {
    let chunks = data''')
    rejected(compiler, tmp_path, mutation(src, 'chunks', 'array<string>', '[]', write), 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('# write', 'chunks.pop();'),
    ('# write', 'if k >? 1 { chunks = []; continue }'),
    ('chunks.length-1,', 'chunks.length,'),
    ('chunks[k-1]', 'chunks[k+1]'),
])
def test_no_extra_element(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'in bounds')
