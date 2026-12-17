"""facts_loops verifies strict progress, facts_capture uses typed subscripts,
and facts_forgets must match the forwarded parameter position.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps18/blocks.dewy').read_text()
SCAN, VISIT = SOURCE.split('visit = ', 1)
SCAN = SCAN.replace('        stop += stride', '        stop += stride\n        # write')


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,bad', [('stop', '0'), ('pos', '-1')])
def test_broken_order(compiler, tmp_path, write, name, bad):
    # Leave only the second loop's read dependent on the saved pair.
    src = SCAN.replace('xs[min(stop limit)-1]', 'xs[0]')
    rejected(compiler, tmp_path, mutation(src, name, 'int', bad, write), 'xs[pos]')


@pytest.mark.parametrize('old,new', [
    ('stop += stride', 'stop += 0'), ('stop += stride', 'stop += 1; stop -= 1'),
    ('# write', 'if pos >? 0 { stop = pos; break }'),
    ('# write', 'if pos >? 0 { stop = pos; continue }'),
    ('pos = 0', 'pos = stride'), ('stop += stride', 'stop = pos'),
    ('pos >=? limit', 'pos >? limit'), ('pos += 1', 'pos += 2'),
])
def test_incomplete_progress(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SCAN.replace(old, new), 'xs[pos]')


@pytest.mark.parametrize('write', [
    'rows[i] = []', 'rows[i].clear()', 'let ref = @rows[i]; ref.clear()',
    'loop @row in rows { row.clear() }', 'defer rows[i].clear()',
])
def test_forwards_changed_rows(compiler, tmp_path, write):
    src = 'visit = ' + VISIT.replace('rows[i][j] = j', 'rows[i][j] = j; ' + write)
    rejected(compiler, tmp_path, src, 'rows[i][j]')
