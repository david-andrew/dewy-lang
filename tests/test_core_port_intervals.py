"""Cut mutable paths to facts_text, facts_numeric, facts_slice_prep and facts_capture."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = Path(__file__).parent / 'cases/provergaps23'
SHIFT = (CASES / 'shifts.dewy').read_text().replace('    uint8(x)', '    # write\n    uint8(x)')
TEXT = (CASES / 'byte_floor.dewy').read_text().replace('(s:string)', '(arg:string)').replace(
    '    if s', '    let s = arg\n    if s').replace('    let bytes', '    # write\n    let bytes')
FRACTION = '''parent = (j:int64):>int64 => {
    let divisor:int64 = 2
    # write
    int64((j - 1) / divisor)
}
main = () => printl(parent(int64.min))
'''
# The writes that leave their value known: after any other the divisor may also be zero.
STORED = ('x = bad', 'let p = @x; p = bad', 'let other = bad; [x other] = [other x]',
          'let copy = x; copy = bad; x = copy', 'let a = [x]; a.extend(a); a[1] = bad; x = a[1]')


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('src,subject,ty,bad,error', [
    (TEXT, 's', 'string', '""', 'in bounds'),
    (SHIFT, 'x', "uint64<overflow='wrap'>", 'uint64.max', 'fit'),
    (FRACTION, 'divisor', 'int64', '1', 'fit'),
], ids=['bytes', 'shift', 'parent'])
def test_changed_operand(compiler, tmp_path, write, src, subject, ty, bad, error):
    if subject == 'divisor' and write not in STORED:
        error = 'cannot prove divisor is nonzero'
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write), error)


@pytest.mark.parametrize('src,error', [
    (TEXT.replace('bytes[0]', 'bytes[1]'), 'in bounds'),
    (TEXT.replace('if s =? ""', 'if s =? "a"'), 'in bounds'),
    (SHIFT.replace('>>= 8', '>>= 7'), 'fit'),
    (SHIFT.replace('>=? 1 << 8', '>? 1 << 8'), 'fit'),
    (FRACTION.replace('j - 1', 'j * 3'), 'fit'),
    (FRACTION.replace('j:int64', 'j:int'), 'fit'),
    (FRACTION.replace('= 2', '= -1'), 'fit'),
], ids=['inclusive', 'empty', 'short', 'boundary', 'product', 'open', 'negative'])
def test_interval_end(compiler, tmp_path, src, error):
    rejected(compiler, tmp_path, src, error)
