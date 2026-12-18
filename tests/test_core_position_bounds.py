"""fact_result_ranges uses snapshots and facts_pushes demands real loop transfers."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = Path(__file__).parent / 'cases/provergaps20'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,subject,bad,reason', [
    ('previous', 'month', '15', 'assertion'),
    ('position', 'at', '100', 'in bounds'),
    ('position', 'size', '-10', 'in bounds'),
])
def test_stale_positions(compiler, tmp_path, name, subject, bad, reason, write):
    src = (CASES / f'{name}.dewy').read_text()
    rejected(compiler, tmp_path, mutation(src, subject, 'int', bad, write), reason)


@pytest.mark.parametrize('old,new', [
    ('check(month)', 'check(1)'),
    ('<=? 12 { return Bad', '<=? 15 { return Bad'),
    ('return Bad[month]', 'return [1 2]'),
    ('year-1 12', 'year-1 13'),
    ('month-1', 'month-2'),
    ('# result', 'm = 13'),
])
def test_tuple_needs_both_bounds(compiler, tmp_path, old, new):
    src = (CASES / 'previous.dewy').read_text()
    rejected(compiler, tmp_path, src.replace(old, new), 'assertion')


@pytest.mark.parametrize('old,new', [
    ('k >? size', 'k >=? size - 1'),
    ('i-k+1 k', 'i-k+1 (-10)'),
    ('# write', 'if k >? 3 { [at size] = [100 0]; continue }'),
    ('# write', 'if k >? 3 { at = 100; break }'),
])
def test_bad_backedge_or_exit(compiler, tmp_path, old, new):
    src = (CASES / 'position.dewy').read_text()
    rejected(compiler, tmp_path, src.replace(old, new), 'in bounds')
