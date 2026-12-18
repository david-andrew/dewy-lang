"""facts_ranges and facts_summaries must recheck each possible write."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = Path(__file__).parent / 'cases/provergaps20'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,subject,bad,reason', [
    ('lines', 'start', '100', 'slice'),
    ('cap', 'count', '33', 'shift count'),
    ('cap', 'count', '-1', 'shift count'),
])
def test_stale_counter(compiler, tmp_path, write, name, subject, bad, reason):
    src = (CASES / f'{name}.dewy').read_text()
    rejected(compiler, tmp_path, mutation(src, subject, 'int', bad, write), reason)


@pytest.mark.parametrize('change', ['i + 3', 'if i =? 0 { i + 3 } else { i + 1 }', 'data.length'])
def test_cursor_runs_ahead(compiler, tmp_path, change):
    src = (CASES / 'lines.dewy').read_text().replace('i + 1', change)
    rejected(compiler, tmp_path, src, 'slice')


@pytest.mark.parametrize('change', ['limit + 1', '-1', 'bits(n)', 'min(limit bits(n)) - 1'])
def test_all_returns_obey_cap(compiler, tmp_path, change):
    src = (CASES / 'cap.dewy').read_text().replace('return limit', 'return ' + change)
    rejected(compiler, tmp_path, src, 'shift count')


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('predicate', ['any', 'all'])
def test_callback_writes(compiler, tmp_path, write, predicate):
    src = (CASES / 'callback.dewy').read_text().split('\n', 1)[1]
    src = src.replace('any((c) => c >=? 128)', predicate + '((c) => { # write\n c >=? 128 })')
    # An explicit capture needs a local. Return the changed snapshot to
    # the global in the same predicate invocation.
    if '$capture' in write:
        src = src.replace('# write', 'let slot = table; # write\n table = slot')
        write = write.replace('x', 'slot')
    changed = mutation(src, 'table', 'dict<string int>', 'dict<string int>()', write)
    rejected(compiler, tmp_path, changed, 'key is in the dictionary')
