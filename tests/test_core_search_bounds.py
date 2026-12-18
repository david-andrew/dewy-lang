"""facts_loops and facts_summaries check each exit and iteration independently."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps20/search.dewy').read_text()
HELPER = SOURCE.split('parts =')[0]


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,bad', [('lower', '100'), ('upper', '-1'), ('found', '100')])
def test_stale_search_bounds(compiler, tmp_path, write, subject, bad):
    src = HELPER + '''check = (xs:array<string> i:int64 j:int64) => {
    let lower = i
    let upper = j
    let found = search(xs "-" lower upper)
    # write
    if found <? 0 { return }
    $assert lower <=? found
    $assert found <? upper
}
check(["-"] 0 1)
'''
    rejected(compiler, tmp_path, mutation(src, subject, 'int64', bad, write), 'assertion')


@pytest.mark.parametrize('write', WRITES)
def test_carried_search_position(compiler, tmp_path, write):
    src = SOURCE.replace('k = k + 3', 'k = k + 3\n        # write')
    rejected(compiler, tmp_path, mutation(src, 'i', 'int64', '100', write), 'slice')


@pytest.mark.parametrize('old,new', [
    ('return -1', 'return 0'),
    ('max(start 0)', '0'),
    ('min(stop chars.length)', 'chars.length'),
    ('k = k + 3', 'k = 0'),
    ('i = k + 1', 'i = k + 2'),
    ('if k <? 0', 'if k <? -1'),
])
def test_missing_bound(compiler, tmp_path, old, new):
    src = SOURCE.replace('let j = xs.length', 'let j = xs.length - 1')
    rejected(compiler, tmp_path, src.replace(old, new), 'slice')
