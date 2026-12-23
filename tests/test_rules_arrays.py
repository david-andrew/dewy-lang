"""Rules about arrays and matrices that once claimed too much. Each section holds programs the
prover must reject (`!`), because they go out of bounds or store a value that does not fit, and
near ones it must accept (`=`, with what they print)."""
import re
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAMS = ''

# Summing integers along an axis gives exact totals: the element type does not hold them.
PROGRAMS += r'''
### axis-sum-word = [9223372036854775808/2]
main = () => {
    let m:array<int64 length=[2 2]> = [9223372036854775807 1; 1 1]
    printl("{sum(m 0)}")
}
### axis-sum-unsigned = [18446744073709551616/0]
main = () => {
    let m:array<uint64 length=[2 2]> = [18446744073709551615 1; 0 0]
    printl("{sum(m 1)}")
}
### axis-sum-narrow = [200/200]
main = () => {
    let m:array<int8 length=[2 2]> = [100 100; 100 100]
    printl("{sum(m 1)}")
}
### axis-sum-refined = [3/4]
main = () => {
    let m:array<0|1|2 length=[2 2]> = [1 2; 2 2]
    printl("{sum(m 1)}")
}
### axis-sum-literals = [4/5]
main = () => {
    let m:array<2|3 length=[2 2]> = [2 2; 2 3]
    printl("{sum(m 0)}")
}
### axis-sum-bits = [2/1/1]
main = () => {
    let m:array<0|1 length=[2 3]> = [1 0 1; 1 1 0]
    printl("{sum(m 0)}")
}
### axis-sum-empty = [0/0/0]/[]
main = () => {
    let m:array<int64 length=[_ _]> = zeros<int64>(0 3)
    printl("{sum(m 0)} {sum(m 1)}")
}
### axis-sum-float = [3.0/4.5]
main = () => {
    let m:array<float64 length=[2 2]> = [1.0 2.0; 2.0 2.5]
    printl("{sum(m 1)}")
}
### axis-sum-store !
main = () => {
    let m:array<int64 length=[2 2]> = [9223372036854775807 1; 1 1]
    let total:int64 = sum(m 0)[0]
    printl("{total}")
}
'''

# Running totals and differences of 64-bit integers are exact too.
PROGRAMS += r'''
### cumsum-word = [9223372036854775807/9223372036854775808]
main = () => {
    let xs:array<int64> = [9223372036854775807 1]
    printl("{xs.cumsum}")
}
### diff-word = [18446744073709551614]
main = () => {
    let xs:array<int64> = [(-9223372036854775807) 9223372036854775807]
    printl("{xs.diff}")
}
### cumsum-index = 6/1
main = () => {
    let xs:array<int64> = [3 1 2]
    printl("{xs.cumsum[2]} {xs.diff[1]}")
}
### cumsum-store !
main = () => {
    let xs:array<int64> = [9223372036854775807 1]
    let total:int64 = xs.cumsum[1]
    printl("{total}")
}
'''


PARTS = re.split(r'^### (.*)$', PROGRAMS, flags=re.M)[1:]
CASES = {head.split()[0]: (head.split()[1], head.split(maxsplit=2)[2:], source)
         for head, source in zip(PARTS[::2], PARTS[1::2])}
assert len(CASES) * 2 == len(PARTS)


@pytest.mark.parametrize('name', CASES)
def test_array_rule(compiler, tmp_path, name):
    kind, expected, source = CASES[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    result = subprocess.run([str(compiler), '--internal-proof-check', 'build', str(path), '-o', str(tmp_path / name)],
                            capture_output=True, text=True, timeout=patience(60))
    if kind == '!':
        assert result.returncode != 0
        assert re.search('cannot prove|refuted|not in bounds', result.stderr), result.stderr
        return
    assert result.returncode == 0, result.stderr
    ran = subprocess.run([str(tmp_path / name)], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout.split()) == (0, ''.join(expected).split('/')), ran.stderr
