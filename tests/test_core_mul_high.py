"""A product's bits bound its right shift: the high word of two uint64s fits in uint64."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps25/mulhi.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_product(compiler, tmp_path, write):
    bad = 'int(uint64.max) * int(uint64.max) * 2'
    rejected(compiler, tmp_path, mutation(SOURCE, 'p', 'int', bad, write), 'p >> 64')


@pytest.mark.parametrize('old,new', [
    ('uint64(p >> 64)', 'uint64(p >> 63)'),
    ('int(x) * int(y)', 'int(x) * int(y) + int(x)'),
    ('int(x) * int(y)', 'int(x) * int(y) * 2'),
    ('int(x) * int(y)', 'int(x) * int(y) - 1'),
    ('int(x) * int(y)', '(int(x) - int(y)) * int(y)'),
    ('    # write\n', '    p = p + 1\n'),
])
def test_bad_product(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'p >> 6')
