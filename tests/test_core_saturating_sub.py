"""Below `max(p q)` and not below q is below p; above `min(p q)` likewise."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps25/saturating_sub.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_child(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'child', 'int', '1000', write), 'data[child')


@pytest.mark.parametrize('old,new,error', [
    ('loop child <=? max(end_ - 2 0)', 'loop child <=? max(end_ - 1 0)', 'data[child + 1]'),
    ('loop child <=? max(end_ - 2 0)', 'loop child <=? max(end_ - 2 1)', 'data[child'),
    ('    let child = 2 * hole + 1\n', '    let child = 2 * hole\n', 'data[child'),
    ('loop i <=? max(data.length - 2 0)', 'loop i <=? max(data.length - 2 data.length)', 'data[i'),
    ('    let i = 1\n', '    let i = 0\n', 'data[i'),
    ('min(k data.length) <? data.length', 'min(k data.length) <=? data.length', 'data[k]'),
    ('min(k data.length) <? data.length', 'min(k data.length + 1) <? data.length + 1', 'data[k]'),
    ('min(k data.length) <? data.length', 'max(k data.length) <? data.length + 1', 'data[k]'),
])
def test_bad_extremum(compiler, tmp_path, old, new, error):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), error)
