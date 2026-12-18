"""facts_capture and facts_library preserve only nonempty emissions through join."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps20/emissions.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject', ['s', 'r'])
def test_stale_text(compiler, tmp_path, write, subject):
    src = SOURCE.replace('show = (s:string) => {', 'show = (text:string) => {\n    let s = text')
    marker = 'let r' if subject == 's' else 'printl'
    src = src.replace(marker, '# write\n        ' + marker)
    rejected(compiler, tmp_path, mutation(src, subject, 'string', '""', write), 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('s.length >? 0', 's.length >=? 0'),
    ('else { c }', 'else { "" }'),
    ('else { c }', 'else { "{s[..0)}" }'),
    ('if c in?', 'if c not=? "a" if c in?'),
    ('escape(s)', 'escape("")'),
])
def test_missing_emission(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'in bounds')
