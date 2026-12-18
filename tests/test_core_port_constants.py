"""Closed stores and byte views in facts_routes and integer limits in refine_rare."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = Path(__file__).parent / 'cases/provergaps23'
INIT = (CASES / 'initialized.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad,expr,use,error', [
    ('cells', 'array<uint8>', '[]', 'table', 'printl(cells[4])', 'in bounds'),
    ('span', 'int64', '-1', 'second', 'printl(uint64(span))', 'fit'),
])
def test_replaced_copy(compiler, tmp_path, write, subject, ty, bad, expr, use, error):
    src = INIT.split('main =')[0] + f'''main = () => {{
    let {subject} = {expr}
    # write
    {use}
}}
'''
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write), error)


@pytest.mark.parametrize('old,new,error', [
    ('table[4]', 'table[5]', 'in bounds'),
    ('"abcé"', '""', 'in bounds'),
    ('tick:int64 = 1', 'tick:int64 = -1', 'fit'),
    ('60 * second', '10000000000 * second', 'fit'),
])
def test_outside_constant(compiler, tmp_path, old, new, error):
    rejected(compiler, tmp_path, INIT.replace(old, new), error)


def test_early_read(compiler, tmp_path):
    src = 'let early = read_later()\n' + INIT + 'read_later = ():>int64 => 5 // second\n'
    rejected(compiler, tmp_path, src, 'before it has its value')


@pytest.mark.parametrize('bound,error', [
    ('int64.max // 0', 'divides by zero'),
    ('int64.min // -1', 'overflows int64'),
    ('uint64.max // 2', 'overflows int64'),
    ('v.max // 2', 'unsupported refinement term'),
])
def test_nonconstant_or_overflow(compiler, tmp_path, bound, error):
    src = f'''V:type = [max:int64]
limit = (v:V n:int64<(<=? {bound})>):>int64 => n
main = () => printl(limit(V[8] 1))
'''
    rejected(compiler, tmp_path, src, error)
