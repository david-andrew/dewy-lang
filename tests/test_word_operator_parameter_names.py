"""A word operator named as a later or untyped parameter, `(x:int in:bytes)` or `(in)`, is
reported where it is written (compiler/dewy_reader.dewy, rd_dc_parameter_word and
rd_dc_parameter_word_next), as a first typed parameter already was, not as an
unparsable statement.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path


@pytest.mark.parametrize('params, column', [
    ('(x:int in:array<uint8>)', 12),
    ('(x:array<uint8> in:int)', 21),
    ('(x:int in)', 12),
    ('(in)', 6),
    ('(x:int as:int)', 12),
])
def test_word_operator_parameter_is_named(compiler, tmp_path, params, column):
    word = 'as' if 'as:' in params else 'in'
    path = tmp_path / 'p.dewy'
    path.write_text(f'f = {params} => 1\nmain = () => printl(f)\n')
    result = subprocess.run([compiler, path], capture_output=True, text=True)
    assert f'p.dewy:1:{column}: error: `{word}` is a word operator, not a name. Rename it to `{word}_`' in result.stderr, result.stderr
    assert 'could not parse' not in result.stderr, result.stderr


def test_membership_after_a_parameter_list_still_parses(compiler, tmp_path):
    path = tmp_path / 'p.dewy'
    path.write_text('f = (x:int y:array<int>):>bool => x in? y\nmain = () => printl(f(1 [1 2]))\n')
    result = subprocess.run([compiler, path], capture_output=True, text=True)
    assert result.returncode == 0 and result.stdout.strip() == 'true', result.stderr


def test_report_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = messages(client, tmp_path, 'f = (x:int in:int) => x\nmain = () => printl(f(1 2))\n', name='param.dewy')
        assert any('`in` is a word operator, not a name' in m for m in found), found
    finally:
        client.close()
