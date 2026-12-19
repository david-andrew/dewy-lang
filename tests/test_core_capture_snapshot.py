"""A `$capture` array snapshot keeps its creation length unless the closure resizes it."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps26/capture_snapshot.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_snapshot(compiler, tmp_path, write):
    if write == 'global':
        pytest.skip('a capture names a local')
    rejected(compiler, tmp_path, mutation(SOURCE, 'xs', 'array<int64>', '[]', write), 'xs[0]')


@pytest.mark.parametrize('old,new', [
    ('[20 22]', '[]'),
    ('        xs[0] += 1\n', '        if xs.length >? 0 {xs.pop();}\n        xs[0] += 1\n'),
    ('        xs[0] += 1\n', '        xs = []\n        xs[0] += 1\n'),
    ('        xs[0] += 1\n', '        xs.clear()\n        xs[0] += 1\n'),
    ('        xs[0] += 1\n', '        xs[0] += 1\n        xs.pop();\n'),
    ('    # write\n', '    xs.pop();\n    xs.pop();\n'),
    ('($capture xs):>int64', '():>int64'),
])
def test_bad_snapshot(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'xs[0]')


def test_resized_by_call(compiler, tmp_path):
    """A call that takes the snapshot by place may resize it."""
    source = SOURCE.replace('counter = ():>void => {', 'shrink = (@v:array<int64>):>void => {v = []}\ncounter = ():>void => {', 1)
    source = source.replace('        xs[0] += 1\n', '        shrink(@xs)\n        xs[0] += 1\n', 1)
    rejected(compiler, tmp_path, source, 'xs[0]')
