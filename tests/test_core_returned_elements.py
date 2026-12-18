"""facts_loops and facts_summaries forward only proven element intervals."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps20/week.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,site', [('result', '# write'), ('indices', '# caller')])
def test_replaced_week(compiler, tmp_path, write, subject, site):
    src = mutation(SOURCE, subject, 'array<int>', '[7]', write, site)
    rejected(compiler, tmp_path, src, 'in bounds')


@pytest.mark.parametrize('change', [
    'if start <? 0 { return [-1] }',
    'result.push(7)',
    'result.extend([-1])',
    'if result.length >? 0 { result[0] = -1 }',
    'loop @item in result { item = 7 }',
    'let alias = @result; alias.push(-1)',
])
def test_outlier(compiler, tmp_path, change):
    rejected(compiler, tmp_path, SOURCE.replace('# write', change), 'in bounds')
