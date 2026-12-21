"""facts_loops: counters advanced together from values keep the difference entry gave them.

Two integer counters that start from values rather than constants (`xl = x.length`, `yl = y.length`)
get the entry limit on their difference from an entry row or their entry bounds; the loop head keeps
it only when the back edge entails it too, as for counters starting from constants.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


COUNTERS = (Path(__file__).parent / 'cases/domainsweep14/value_counters.dewy').read_text()
SUFFIX = 'yl - 1'
SLICE = 'xs[last..index)'


@pytest.mark.parametrize('write', WRITES)
def test_stale_yl(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(COUNTERS, 'yl', 'int64', '0', write), SUFFIX)


@pytest.mark.parametrize('old,new,error', [
    # one counter steps further than the other
    ('        yl -= 1\n', '        yl -= 2\n', SUFFIX),
    # one steps only sometimes
    ('        xl -= 1\n', '        if xl >? 1 {xl -= 1}\n', SUFFIX),
    # no entry relation, or the opposite one
    ('    if x.length >? y.length {return 0}\n', '', SUFFIX),
    ('    if x.length >? y.length {return 0}\n', '    if x.length <? y.length {return 0}\n', SUFFIX),
    # the entry relation through a bound that does not hold
    ('    let last = 0\n', '    let last = 1\n', SLICE),
    # the mark moving past the cursor
    ('        last = index + 1\n', '        last = index + 2\n', SLICE),
    ('        last = index + 1\n        index += 1\n', '        index += 1\n        last = index + 1\n', SLICE),
    # the mark starting from a value that may be past the cursor's
    ('    let last = 0\n', '    let last = max(start 1)\n', SLICE),
])
def test_value_counters_rejected(compiler, tmp_path, old, new, error):
    assert old in COUNTERS
    rejected(compiler, tmp_path, COUNTERS.replace(old, new, 1), error)
