"""A read from a constant table ranges over the table's values within the path's interval (fact_tables)."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps25/table_size.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_read(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'x', 'uint8', '1', write), 'buf[1]')


@pytest.mark.parametrize('old,new', [
    ('s1 = 0x02', 's1 = 0x01'),
    ('[aa s1 s2 0xF1]', '[aa s1 s2 0xE8]'),
    ('if x >=? aa', 'if x >? aa'),
    ('let sz = int(x and 7)', 'let sz = int(x and 4)'),
    ('let sz = int(x and 7)', 'let sz = int(x >> 4)'),
    ('let x = first[buf[0] and 3]\n    if x >=? aa', 'let x = first[buf[0] and 3] or 0x08\n    if x >=? aa'),
    ('# write', 'first[1] = 0x01'),
    ('# write', 's1 = 0x01'),
])
def test_bad_table(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'buf[1]')
