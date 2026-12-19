"""A loop that reassigns `xs = [xs... e]` only grows xs (fact_spread_grow)."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps26/loop_spread.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_xs(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'xs', 'array<int64>', '[]', write), 'xs[1]')


@pytest.mark.parametrize('old,new', [
    ('        xs = [xs... x]\n', '        xs = [x]\n'),
    ('        xs = [xs... x]\n', '        xs = [xs[2..]... x]\n'),
    ('        xs = [xs... x]\n', '        xs = [xs... x]\n        xs.pop();\n        xs.pop();\n'),
    ('        xs = [xs... x]\n', '        let ys = [xs... x]\n        xs = [ys[3..]... x]\n'),
    ('        xs = [xs... x x]\n', '        xs = [x x]\n'),
])
def test_bad_spread(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'xs[1]')
