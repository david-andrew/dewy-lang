"""A call of a record's field name is told its field in the diagnostic and in its LSP hover."""
# Covers compiler/checks_hints.dewy, compiler/checks_call_errors.dewy and compiler/unresolved_call_names.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

TEMPLATE = '''Box:type = [size:int64 count:int64]

main = ():>void => {
    let b = Box[3 4]
    printl(CALL)
}
'''


@pytest.mark.parametrize('name', ['size', 'count'])
def test_hover_tells_the_field(tmp_path, name):
    source = TEMPLATE.replace('CALL', f'{name}(b)')
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), source, 1)
        hint = f"'{name}' is a field of Box, not a function: `b.{name}` reads it"
        errors = [d['message'] for d in diags if d['severity'] == 1]
        assert any(hint in message for message in errors), errors
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': position(source, f'{name}(b)', 1),
        })
        assert hover is not None, 'missing hover'
        assert hint in hover['contents']['value'], hover
    finally:
        client.close()
