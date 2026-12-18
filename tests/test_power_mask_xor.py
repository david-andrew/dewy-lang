"""`x ^ MASK`, an exponent far too large to be meant, warns `did you mean xor`
(compiler/habit_warnings.dewy, the exponent's value from compiler/arithmetic_calls.dewy).

Python's `^` is Dewy's power: a port's `x ^ _ALL_ONES` raises `x` to the power 2^32 - 1.
The warning fires for an exponent above 64 on a fixed-width base, or all ones of 16
bits or more on any base, whether the exponent is a literal or names a constant;
ordinary powers stay quiet, and the suggested `xor` compiles without it.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

CONSTS = 'const WIDTH = 32\nconst _ALL_ONES = (2^WIDTH) - 1\n'


def check(compiler, tmp_path, body):
    path = tmp_path / 'p.dewy'
    path.write_text(CONSTS + f'main = () => {{\n    let x:uint32 = 5\n    let n:int = 5\n    printl({body})\n}}\n')
    return subprocess.run([compiler, 'check', path], capture_output=True, text=True)


@pytest.mark.parametrize('body, shown', [
    ('n ^ _ALL_ONES', '(`_ALL_ONES` is 4294967295) is rarely meant: did you mean `n xor _ALL_ONES`?'),
    ('x ^ 255', 'is rarely meant: did you mean `x xor 255`?'),
    ('n ^ 65535', 'is rarely meant: did you mean `n xor 65535`?'),
])
def test_mask_exponent_warns(compiler, tmp_path, body, shown):
    result = check(compiler, tmp_path, body)
    assert f'warning: `{body}` is exponentiation, not bitwise XOR, and an exponent this large {shown}' in result.stderr, result.stderr
    repaired = check(compiler, tmp_path, body.replace(' ^ ', ' xor '))
    assert repaired.returncode == 0 and 'bitwise XOR' not in repaired.stderr, repaired.stderr


@pytest.mark.parametrize('body', ['2 ^ 100', 'n ^ 100', '2 ^ 255', 'x ^ 3', 'n ^ WIDTH'])
def test_ordinary_powers_stay_quiet(compiler, tmp_path, body):
    result = check(compiler, tmp_path, body)
    assert 'bitwise XOR' not in result.stderr, result.stderr


def test_warning_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        source = CONSTS + 'f = (n:int):>int => n ^ _ALL_ONES\nmain = () => printl(f(1))\n'
        found = messages(client, tmp_path, source, name='mask.dewy')
        assert any('did you mean `n xor _ALL_ONES`?' in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'mask.dewy').as_uri()},
            'position': position(source, 'n ^ _ALL_ONES', 0),
        })
        assert res is not None and 'did you mean `n xor _ALL_ONES`?' in res['contents']['value'], res
    finally:
        client.close()
