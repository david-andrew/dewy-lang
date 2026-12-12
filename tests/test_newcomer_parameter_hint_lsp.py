"""dewy_reader suggestions show the exact edit in diagnostics and hover."""

import pytest

from tests.test_core_editor_features import Client, compiler_path


@pytest.mark.parametrize(('text', 'broken', 'fix', 'hint'), [
    (
        'adjust = (rows : @array<array<int64>>):>void => { rows.push([1]) }\n'
        'main = () => { let rows:array<array<int64>> = []; adjust(@rows) }\n',
        'rows : @', '@rows:',
        'Replace `rows : @` with `@rows:` and keep the type after it',
    ),
    (
        'transfer = (from:int):>int => from\n'
        'main = () => printl(transfer(1))\n',
        'from', 'from_',
        'Rename it to `from_` here and where you use it',
    ),
])
def test_parameter_hint_repair_compiles_and_appears_in_hover(tmp_path, text, broken, fix, hint):
    source = tmp_path / 'repair.dewy'
    source.write_text(text)
    uri = source.as_uri()
    editor = Client(compiler_path(), tmp_path)
    try:
        diagnostics = editor.set_text(uri, text, 1)
        error = next(diag for diag in diagnostics if diag['severity'] == 1)
        assert hint in error['message'], diagnostics
        hover = editor.request('textDocument/hover', {
            'textDocument': {'uri': uri},
            'position': error['range']['start'],
        })
        assert hover and hint in hover['contents']['value'], hover
        repaired = editor.set_text(uri, text.replace(broken, fix), 2)
        assert not [diag for diag in repaired if diag['severity'] == 1], repaired
    finally:
        editor.close()
