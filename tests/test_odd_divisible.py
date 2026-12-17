"""Signed divisibility lowering in compiler/lower_group.dewy."""

import re
import subprocess

import pytest

from tests.support import compiler


@pytest.mark.parametrize('release', [False, True])
def test_odd_divisible(compiler, tmp_path, release):
    # Around the largest positive and negative multiple the biased product
    # crosses an unsigned boundary. Include odd composite divisors as well.
    divisors = (3, 5, 9, 31, 127, 65535, 2**32 + 1, 2**62 + 1, 2**63 - 1)
    words = {-2**63, 2**63 - 1, -1, 0, 1}
    functions, calls = [], []
    for d in divisors:
        last = ((2**63 - 1) // d) * d
        for value in (d, last):
            for i in (value - 1, value, value + 1):
                if i < 2**63:
                    words.update((i, -i))
        functions.append(f'by{d} = (x:int64):>bool => x % {d} =? 0')
        calls.append(f'printl(by{d}(x))')
    values = sorted(words)
    source = tmp_path / 'divisible.dewy'
    source.write_text('\n'.join([
        *functions, 'main = ():>void => {',
        'let words:array<int64> = [' + ' '.join(map(str, values)) + ']',
        'loop x in words {', *calls, '}', '}', '',
    ]))
    binary = tmp_path / 'divisible'
    built = subprocess.run([compiler, 'build', source, '--ir', '-o', binary,
                            *(['--release'] if release else [])], capture_output=True, text=True)
    assert built.returncode == 0, built.stderr
    if not release:
        body = next(f for f in re.split(r'^fn ', built.stdout, flags=re.MULTILINE)
                    if f.startswith('f_by9_'))
        assert ' = mul ' in body and ' = leu ' in body
        assert ' = rems ' not in body and ' = mulhs ' not in body
    output = subprocess.check_output([binary], text=True).splitlines()
    assert output == [str(x % d == 0).lower() for x in values for d in divisors]
