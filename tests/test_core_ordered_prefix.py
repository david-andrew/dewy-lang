"""facts_capture must prove an uninterrupted scan of the same ordered pair."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps21/prefix.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject', ['low', 'high', 'xs'])
def test_stale_prefix(compiler, tmp_path, write, subject):
    if subject == 'xs':
        src = mutation(SOURCE, subject, 'array<string>', '[]', write, '# changed')
        rejected(compiler, tmp_path, src, 'slice')
    else:
        src = mutation(SOURCE, subject, 'array<string>', '["a" "b"]', write)
        rejected(compiler, tmp_path, src, 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('0.. and part', '1.. and part'),
    ('high[i]', 'high[i+1]'),
    ('return low[..i)', 'continue'),
    ('let high = max(m)', 'let high = max([["a"]])'),
    ('let low = min(m)', 'let low = max(m)'),
    ('let s2 = max(m)', 'let s2 = max([""])'),
    ('c not=? s2[i]', 'c =? s2[i]'),
    ('c in s1.chars', 'c in s2.chars'),
])
def test_incomplete_scan(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('return low\n', 'return high\n'),
    ('return low[..i)', 'return low[..i]'),
    ('return low[..i)', 'return low'),
    ('return []', 'return ["unrelated"]'),
    ('prefix([xs ys])', 'prefix([ys ys])'),
])
def test_result_requires_both_inputs(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'slice')
