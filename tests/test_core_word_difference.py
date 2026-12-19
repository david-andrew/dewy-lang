"""A nonnegative difference of two int64s fits in uint64 (fact_word_difference, fact_row_floor)."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps26/word_difference.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_length(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'length', 'int', '-1', write), 'uint64(length)')


@pytest.mark.parametrize('old,new', [
    ('if length >=? 8', 'if length >=? -1'),
    ('if length >=? 8', 'if length <=? 8'),
    ('let length = b - a', 'let length = b - a + 1'),
    ('let length = b - a', 'let length = b - 2 * a'),
    ('let length = b - a', 'let length = int(b) - a + int(b)'),
    ('span = (a:int64 b:int64)', 'span = (a:int b:int64)'),
    ('span = (a:int64 b:int64)', 'span = (a:int64 b:int)'),
])
def test_bad_difference(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'uint64(length)')
