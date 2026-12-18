"""facts_summaries only forwards group counts from the original entry pattern."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps20/groups.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad,site', [
    ('parts', 'array<string>', '[]', '# write'),
    ('p', 'Regex', 'regex("ab")', '# pattern write'),
])
def test_stale_groups(compiler, tmp_path, write, subject, ty, bad, site):
    src = mutation(SOURCE, subject, ty, bad, write, site)
    rejected(compiler, tmp_path, src, 'in bounds: `parts[')


@pytest.mark.parametrize('old,new', [
    ('(a)(b)', '(a)b'),
    ('let m = s.find(r', 'r = regex("ab"); let m = s.find(r'),
    ('s.find(r', 's.find(regex("ab")'),
    ('return m', 'm.groups = []; return m'),
    ('return m', 'if s.length =? 2 { m.groups = []; return m }; return m'),
    ('m.groups\n', 'm.groups\n        parts = []\n'),
])
def test_short_or_unrelated_groups(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'in bounds: `parts[')
