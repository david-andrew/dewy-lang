"""`x << k >> j` on a fixed-width value warns that the `<<` is exact
(compiler/binary_operator_checks.dewy, br_warn_exact_shift).

Go's `int32(x) << 31 >> 31` sign-extends bit 0 through wraparound; in Dewy the
intermediate is exact, so the pair gives `x` back. The warning fires only where the
exact `<<` can leave its type, names the repair, and the repairs compute Go's answer.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

HEAD = 'main = () => {\n    let x:uint8 = 0xF1\n    let z:uint32 = 0xFF\n    let a:int64 = 5\n'


def run(compiler, tmp_path, body):
    path = tmp_path / 'p.dewy'
    path.write_text(HEAD + f'    printl({body})\n}}\n')
    return subprocess.run([compiler, path], capture_output=True, text=True)


@pytest.mark.parametrize('body, shown, value', [
    ('int32(x) << 31 >> 31',
     "`int32(x) << 31` is exact in Dewy (integers don't wrap), so `<< 31 >> 31` gives `x` back. "
     "To spread bit 0, write `-(x & 1)`; for C's wraparound, write `int32<overflow='wrap'>(x) << 31 >> 31`",
     '241'),
    ('z << 28 >> 26',
     "`z << 28` is exact in Dewy (integers don't wrap), so `<< 28 >> 26` is `z << 2`. "
     "For C's wraparound, write `uint32<overflow='wrap'>(z) << 28 >> 26`",
     '1020'),
    ('(z << 4) >> 6',
     "`z << 4` is exact in Dewy (integers don't wrap), so `<< 4 >> 6` is `z >> 2`. "
     "For C's wraparound, write `uint32<overflow='wrap'>(z) << 4 >> 6`",
     '63'),
])
def test_exact_shift_pair_warns(compiler, tmp_path, body, shown, value):
    result = run(compiler, tmp_path, body)
    assert result.returncode == 0 and result.stdout.strip() == value, result.stderr
    assert f'warning: {shown}' in result.stderr, result.stderr


@pytest.mark.parametrize('body, value', [
    ("int32<overflow='wrap'>(x) << 31 >> 31", '-1'),
    ('-(x & 1)', '-1'),
    ("uint32<overflow='wrap'>(z) << 28 >> 26", '60'),
])
def test_repairs_compute_the_wrapped_answer(compiler, tmp_path, body, value):
    result = run(compiler, tmp_path, body)
    assert result.returncode == 0 and result.stdout.strip() == value, result.stderr
    assert 'is exact in Dewy' not in result.stderr, result.stderr


@pytest.mark.parametrize('body', [
    'int32(x) << 4 >> 4',   # a uint8 shifted by 4 fits int32
    'int32(x) << 23 >> 23',
    'a << 40',              # no `>>` reads it
    'z >> 2',
])
def test_shifts_that_cannot_leave_the_type_stay_quiet(compiler, tmp_path, body):
    result = run(compiler, tmp_path, body)
    assert 'is exact in Dewy' not in result.stderr, result.stderr


def test_warning_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        source = 'f = (x:uint8):>int32 => int32(x) << 31 >> 31\nmain = () => printl(f(1))\n'
        found = messages(client, tmp_path, source, name='shift.dewy')
        assert any('gives `x` back' in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'shift.dewy').as_uri()},
            'position': position(source, 'int32(x) << 31', 0),
        })
        assert res is not None and 'gives `x` back' in res['contents']['value'], res
    finally:
        client.close()
