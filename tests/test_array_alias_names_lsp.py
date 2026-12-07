"""Array-shaped type alias names appear in LSP diagnostics."""
# Covers compiler/type_ops.dewy.
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_array_alias_names_in_lsp_diagnostics(client, tmp_path):
    source = (
        'Vec3:type = array<int length=3>\n'
        'main = () => {\n'
        '    let xs:array<Vec3> = [1 2]\n'
        '    printl(xs.length)\n'
        '}\n'
    )
    found = messages(client, tmp_path, source, name='vec3.dewy')
    text = '\n'.join(found)
    assert 'expected Vec3, found int' in text, found

    ambiguous = (
        'Vec3A:type = array<int length=3>\n'
        'Vec3B:type = array<int length=3>\n'
        'main = () => {\n'
        '    let ok:Vec3A = [1 2 3]\n'
        '    let bad:array<string> = ["a"]\n'
        '    let out:Vec3B = bad\n'
        '    printl(ok[0] + out[0])\n'
        '}\n'
    )
    found_amb = messages(client, tmp_path, ambiguous, name='amb.dewy')
    text_amb = '\n'.join(found_amb)
    assert 'expected array<int length=3>, found array<string>' in text_amb, found_amb
