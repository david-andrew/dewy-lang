"""A debug build (-g) proves what the other builds prove: a value converted without a change is the
same value to its proofs, though a debugger wants more of the program kept.

The causes were in integer_conversions, explicit_conversions, checks_value_hooks and
coerce_expression."""
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

CASES = Path(__file__).parent / 'cases'

LITERALS = '''W:type = int64<overflow='wrap'>
below = (x:int64<v => v >=? 0 and v <? 12>):>int64 => x
scaled = (k:int64<i => i >=? 0 and i <=? 5>):>int64 => below(int64(W(k)) * 2)
listed = (i:int64<i => i >=? 0 and i <? 3>):>int64 => { const T:array<uint8> = [1 2 3]; below(T[i]) }
main = () => printl(scaled(5) listed(2) below(int64(uint8<overflow='wrap'>(11))))
'''


def run(compiler, source, tmp_path, flags):  # noqa: F811
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', source, *flags, '-o', binary], capture_output=True, text=True,
                           timeout=patience(90))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return ran.stdout


@pytest.mark.parametrize('case', ['uint_guard_cast/lossless_wrapping', 'function_result_ranges/pointwise_sum'])
def test_golden_case(compiler, tmp_path, case):  # noqa: F811
    assert run(compiler, CASES / f'{case}.dewy', tmp_path, ['-g']) == (CASES / f'{case}.out').read_text()


def test_converted_literals(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'literals.dewy'
    source.write_text(LITERALS)
    assert run(compiler, source, tmp_path, ['-g']) == run(compiler, source, tmp_path, []) == '10 3 11\n'
