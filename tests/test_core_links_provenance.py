"""facts_capture certifies bounded links. facts_loops uses them only after activation."""
from pathlib import Path
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps18/links.dewy').read_text()
INDEX = 'key[i]'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,site', [
    ('jump', 'array<int>', '[8 8 8]', 'i = jump[i-1]'),
    ('i', 'int', '-1', 'pos += 1'),
    ('key', 'string', '""', 'pos += 1'),
    ('prior', 'int', '10', 'table.push(prior)'),
    ('table', 'array<int>', '[-1 5]', 'table.push(prior)'),
])
def test_changed_link(compiler, tmp_path, write, name, ty, bad, site):
    # Keep the producer free of unrelated index obligations.
    src = SOURCE.replace('word[prior] =? word[j]', 'prior =? 0').replace(
        'prior = table[prior-1]', 'prior = 0')
    src = src.replace(site, '# write\n            ' + site)
    rejected(compiler, tmp_path, mutation(src, name, ty, bad, write), INDEX)


@pytest.mark.parametrize('old,new', [
    ('table = [0]', 'table = [9]'), ('table = [0]', 'table = [-1]'),
    ('table = [0]', 'table = [0 0]'), ('prior = 0', 'prior = 2'),
    ('prior += 1', 'prior += 2'), ('prior += 1', 'prior += 1; prior += 1'),
    ('prior += 1', 'prior += 1; continue'), ('prior += 1', 'prior -= 1'),
    ('prior = table[prior-1]', 'prior = j + 1'), ('table.push(prior)', 'table.push(j)'),
    ('table.push(prior)', 'table.push(prior+1)'), ('table.push(prior)', 'table.push(-1)'),
    ('if key.is_empty and not data.is_empty return -1', ''),
    ('i =? key.length-1', 'i =? key.length'), ('i = jump[i-1]', 'i = jump[i-1]+1'),
    ('i = jump[i-1]', 'i = -1'), ('let i = 0', 'let i = -1'),
    ('let jump = links(key)', 'let jump = links(data)'),
])
def test_link_without_bound(compiler, tmp_path, old, new):
    src = SOURCE.replace(old, new).replace('word[prior] =? word[j]', 'j =? 1')
    src = src.replace('prior = table[prior-1]', 'prior = 0')
    rejected(compiler, tmp_path, src, INDEX)
