"""A line break in an array literal starts a new row: its help shows in diagnostics and hover."""
# Covers compiler/expr_source_hints.dewy, compiler/coerce_expression.dewy, compiler/checks_call_errors.dewy
# and compiler/witness_ops.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

HELP = 'a line break in an array literal starts a new row; for one row, end line 1 with `\\`'

SOURCE = '''const TABLE:array<uint8 length=4> = [1 2
    3 4]

main = () => printl(TABLE)
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_row_break_help_in_diagnostic_and_hover(client, tmp_path):
    path = tmp_path / 'table.dewy'
    path.write_text(SOURCE)
    diags = client.set_text(path.as_uri(), SOURCE, 1)
    assert any(HELP in d['message'] for d in diags), diags
    res = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(SOURCE, '[1 2', 0),
    })
    assert res is not None
    assert HELP in res['contents']['value'], res


def test_continued_row_has_no_help(client, tmp_path):
    source = SOURCE.replace('[1 2\n', '[1 2 \\\n') + 'bad = ():>int64 => "x"\n'
    path = tmp_path / 'table_ok.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    assert any('type mismatch' in d['message'] for d in diags), diags
    assert not any('starts a new row' in d['message'] for d in diags), diags
