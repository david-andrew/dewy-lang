"""facts_conditions retains late guards. facts_text checks UTF-8 prefix boundaries."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = Path(__file__).parent / 'cases/provergaps23'
PREFIX = (CASES / 'prefix.dewy').read_text()
PENDING = (CASES / 'pending.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad', [
    ('xs', 'array<int64>', '[]'), ('take', 'bool', 'true'), ('s', 'string', '"é"'),
])
def test_late_replacement(compiler, tmp_path, write, subject, ty, bad):
    if subject == 's':
        src = PREFIX.replace('(s:string)', '(arg:string)').replace(
            '    if s.startswith("+") {', '    let s = arg\n    if s.startswith("+") {\n    # write\n    ')
    else:
        src = PENDING.replace(subject + ':', 'arg:').replace(
            '    if take and', f'    let {subject} = arg\n    if take and').replace(
            '    if take return', '    # write\n    if take return')
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write),
             'byte_slice' if subject == 's' else 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('startswith("+")', 'startswith("é")'),
    ('startswith("+")', 'endswith("+")'),
    ('startswith("+")', 'startswith("")'),
    ('byte_slice(1)', 'byte_slice(2)'),
    ('if s.startswith("+")', 'if not s.startswith("+")'),
])
def test_prefix_does_not_cover_cut(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, PREFIX.replace(old, new), 'byte_slice')
