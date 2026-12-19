"""Strictly below both operands of a min is strictly below it; above a max likewise."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps25/min_strict.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_fed(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'fed', 'int', '1000', write), 'input[fed..stop)')


@pytest.mark.parametrize('old,new,error', [
    ('feed = (input:array<uint8> chunk:int64<(>? 0)>)', 'feed = (input:array<uint8> chunk:int64<(>=? -1)>)', 'input[fed..stop)'),
    ('min(fed + chunk input.length)', 'min(fed - chunk input.length)', 'input[fed..stop)'),
    ('max(fed - chunk 0)', 'max(fed - chunk + 1 0)', 'xs[start]'),
    ('max(fed - chunk 0)', 'max(fed - chunk fed)', 'xs[start]'),
    ('fed:int64<0 <? fed <=? xs.length>', 'fed:int64<0 <=? fed <=? xs.length>', 'xs[start]'),
])
def test_bad_extremum_order(compiler, tmp_path, old, new, error):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), error)


def test_fed_past_the_end(compiler, tmp_path):
    """Fed may pass the end when it steps past stop and the guard allows one more."""
    old_step, old_guard = '        fed = stop\n', 'fed >=? input.length'
    assert old_step in SOURCE and old_guard in SOURCE
    source = SOURCE.replace(old_step, '        fed = stop + 1\n', 1).replace(old_guard, 'fed >=? input.length + 2', 1)
    rejected(compiler, tmp_path, source, 'input[fed..stop)')
