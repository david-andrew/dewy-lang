"""Provisional inclusive integer range types: LSP hover and diagnostics."""
# Covers compiler/dewy_reader.dewy, compiler/type_format.dewy, and compiler/ide_text.dewy.
from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_int_range_type_hover_and_diagnostics(client, tmp_path):
    ok_source = (
        'main = () => {\n'
        '    let xs:array<0..4> = [0 1 2 3 4]\n'
        '    let big:array<0..100> = [0 42]\n'
        '    let z = zeros<0..4>(5)\n'
        '    printl(xs.length + big.length + z.length)\n'
        '}\n'
    )
    path = tmp_path / 'ok.dewy'
    path.write_text(ok_source)
    diags = client.set_text(path.as_uri(), ok_source, 1)
    assert not [d for d in diags if d['severity'] == 1], diags
    h_xs = hover_text(client, at(path, ok_source, 'xs.length'))
    assert 'array<0 | 1 | 2 | 3 | 4>' in h_xs, h_xs
    h_big = hover_text(client, at(path, ok_source, 'big.length'))
    assert 'array<0..100>' in h_big, h_big
    assert '<refinement>' not in h_big, h_big

    bad_source = (
        'main = () => {\n'
        '    let x:4..0 = 1\n'
        '    printl(x)\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_source)
    text = '\n'.join(found)
    assert "lower bound (4) cannot exceed its upper bound (0)" in text, found
