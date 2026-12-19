"""`as = 3` on a line of its own declares a word operator: the report names it on its own
line (compiler/dewy_reader.dewy, rd_dc_word_declared_next and the statement's word check),
instead of reading `as` as a cast continuing the line before.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path


@pytest.mark.parametrize('source, where, word', [
    ('const LIMIT = 10\nas = 3\nmain = () => printl(as)\n', '2:1', 'as'),
    ('const LIMIT = 10\nin = 3\nmain = () => printl(in)\n', '2:1', 'in'),
    ('main = () => {\n    let x = 1\n    as = 3\n    printl(as)\n}\n', '3:5', 'as'),
    ('main = () => {\n    as:int = 3\n    printl(as)\n}\n', '2:5', 'as'),
    ('const LIMIT = 10\nas:int = 3\nmain = () => printl(LIMIT)\n', '2:1', 'as'),
    ('main = () => {\n    in:int = 3\n}\n', '2:5', 'in'),
])
def test_word_operator_declaration_is_named_on_its_line(compiler, tmp_path, source, where, word):
    path = tmp_path / 'p.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, path], capture_output=True, text=True)
    assert f'p.dewy:{where}: error: `{word}` is a word operator, not a name' in result.stderr, result.stderr


def test_a_cast_on_the_next_line_still_continues(compiler, tmp_path):
    path = tmp_path / 'p.dewy'
    path.write_text('main = () => {\n    let x = 3\n    let y = x\n        as int64\n    printl(y)\n}\n')
    result = subprocess.run([compiler, path], capture_output=True, text=True)
    assert result.returncode == 0 and result.stdout.strip() == '3', result.stderr


def test_report_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = messages(client, tmp_path, 'const LIMIT = 10\nas = 3\nmain = () => printl(LIMIT)\n', name='decl.dewy')
        assert any('`as` is a word operator, not a name' in m for m in found), found
    finally:
        client.close()
