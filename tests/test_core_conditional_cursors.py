"""facts_loops checks conditional cursor bounds, facts_capture checks retry paths."""
from pathlib import Path
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


HERE = Path(__file__).parent / "cases/provergaps18"
CYCLE = (HERE / 'conditional.dewy').read_text()
RETRY = (HERE / 'retry.dewy').read_text()
ROOT = (HERE / 'truncate.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('src,name,ty,bad,read', [
    (CYCLE, 'key', 'string', '"a"', 'key[i]'),
    (CYCLE, 'i', 'int', '3', 'key[i]'),
    (ROOT, 'n', 'int', '0', '6 // x'),
], ids=['key', 'index', 'root'])
def test_changed_input(compiler, tmp_path, write, src, name, ty, bad, read):
    if src == CYCLE:
        src = src.replace('# write', 'if item =? " " {\n            # write\n        }')
    rejected(compiler, tmp_path, mutation(src, name, ty, bad, write), read)


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad', [('table', 'array<int>', '[0]'), ('j', 'int', '9')])
def test_retry_mutates_counts(compiler, tmp_path, write, name, ty, bad):
    # Avoid an earlier failure from the helper's own indexing.
    src = RETRY.replace('s[i] =? s[j]', 'j =? 1').replace('table[i - 1]', '0')
    rejected(compiler, tmp_path, mutation(src, name, ty, bad, write), 'result[j - 1]')


@pytest.mark.parametrize('old,new', [
    ('if key.is_empty panic("empty")', ''), ('i = 0\n', 'i = 1\n'),
    ('# write', 'if key.is_empty { key = "x"; i = 1; continue }'),
    ('# write', 'if item =? " " { i = -1; continue }'),
    ('# write', 'if item =? " " { i = key.length }'),
    ('i =? key.length', 'i >? key.length'), ('i += 1', 'i += 2'),
    ('key[i]', 'key[i+1]'), ('i = 0 }', 'continue }'),
])
def test_lost_invariant(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, CYCLE.replace(old, new), 'key[')


@pytest.mark.parametrize('new', [
    'j += 1; continue', 'break', 'return table', 'table.clear(); continue',
    's = ""; continue', 'if j =? 2 { table = [0]; continue }',
])
def test_invalid_retry(compiler, tmp_path, new):
    src = RETRY.replace('s[i] =? s[j]', 'j =? 1').replace('i = table[i - 1]; continue', new)
    rejected(compiler, tmp_path, src, 'result[j - 1]')


def test_zero_root(compiler, tmp_path):
    rejected(compiler, tmp_path, ROOT.replace('n <? 1', 'n <? 0'), '6 // x')
