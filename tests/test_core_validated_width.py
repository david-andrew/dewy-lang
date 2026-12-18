"""facts_guards and facts_lifecycle retry exact_fact_transfer using success facts.
facts_capture uses the unsigned magnitude when a negation reaches int64.min.
exact_preparation must retain the opposite, narrowing conversion.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = Path(__file__).parent / 'cases/provergaps23'
WIDTH = (CASES / 'validated.dewy').read_text()
SIGNED = (CASES / 'negative.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad', [
    ('width', 'int64', '65'), ('un', 'uint64', 'uint64.max'),
])
def test_changed_operand(compiler, tmp_path, write, subject, ty, bad):
    if subject == 'width':
        src = WIDTH.replace('(width:int64)', '(arg:int64)').replace(
            '    let v =', '    let width = arg\n    let v =').replace(
            '    let n =', '    # write\n    let n =')
    else:
        src = SIGNED.replace('(un:uint64', '(arg:uint64').replace(
            '    let cutoff', '    let un = arg\n    let cutoff').replace(
            '    if neg {return', '    # write\n    if neg {return')
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write), 'fit')


@pytest.mark.parametrize('old,new', [
    ('_e:Bad => { return Bad }', '_e:Bad => uint64(0)'),
    ('return Bad', 'return uint64(2)'),
    ('bits >? 64', 'bits >? 65'),
    ('bits <? 0', 'bits <? -1'),
    ('parse(width)', 'parse(1)'),
    ('n - 1', 'n'),
])
def test_invalid_width(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, WIDTH.replace(old, new, 1), 'fit')


@pytest.mark.parametrize('old,new', [
    ('un >? cutoff', 'un >? cutoff + 1'),
    ('neg and un >?', 'not neg and un >?'),
    ('-int(un)', 'int(un)'),
    ('-int(un)', '-int(un) - 1'),
])
def test_outside_signed_range(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SIGNED.replace(old, new), 'fit')


@pytest.mark.parametrize('write', WRITES)
def test_nested_narrowing(compiler, tmp_path, write):
    src = SIGNED.replace('(un:uint64', '(arg:uint64').replace(
        '    let cutoff', '    let un = arg\n    let cutoff').replace(
        '    if neg {return int64(-int(un))}', '''    if un >? 100 return 0
    # write
    if neg {return int64(int(un))}''')
    rejected(compiler, tmp_path, mutation(src, 'un', 'uint64', 'uint64.max', write), 'fit')
