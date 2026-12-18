"""optional_fill and checker_conditionals require a filled value on every later pass."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps21/threshold.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad', [('top', 'int?', 'empty()'), ('n', 'int64', '0')])
def test_broken_threshold(compiler, tmp_path, subject, ty, bad, write):
    src = mutation(SOURCE, subject, ty, bad, write)
    rejected(compiler, tmp_path, 'empty = ():>int? => none\n' + src, 'may be none')


@pytest.mark.parametrize('old,new', [
    ('n <=? 0', 'n <? 0'),
    ('0.. and elem', '1.. and elem'),
    ('i =? n-1', 'i =? n-2'),
    ('i =? n-1', 'i =? n'),
    ('i <? n', 'i <? n-1'),
    ('if i =? n-1', 'if elem =? 0 { continue }; if i =? n-1'),
    ('top = elem }\n        }', 'top = none }\n        }'),
    ('elem <? top { top = elem', 'elem <? top { top = none'),
    ('elem <? top { top = elem', 'elem <? top { n = n+1'),
    ('elem <? top { top = elem', 'elem <? top { top = none; continue'),
])
def test_pass_must_fill(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 'may be none')
