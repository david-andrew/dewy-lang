"""`none ?? fallback` keeps the fallback's facts: the present arm cannot run."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps26/coalesce_none.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_bytes(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'bytes', 'array<uint8>', '[]', write), 'bytes[1]')


@pytest.mark.parametrize('old,new', [
    ('none ?? [20 22]', 'none ?? [20]'),
    ('none ?? [20 22]', 'short() ?? [20 22]'),
    ('none ?? [20 22]', '(if second =? second {none} else {[7]}) ?? [20 22]'),
])
def test_bad_coalesce(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'bytes[1]')
