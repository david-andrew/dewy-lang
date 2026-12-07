"""Bare integer range types in members(0..4) hover and diagnose in LSP."""
# Covers compiler/reflect_ops.dewy.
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


def test_members_bare_range_hover_and_diagnostics(client, tmp_path):
    ok_source = (
        'main = () => {\n'
        '    let xs = members(0..4)\n'
        '    printl(xs)\n'
        '}\n'
    )
    path = tmp_path / 'ok.dewy'
    path.write_text(ok_source)
    diags = client.set_text(path.as_uri(), ok_source, 1)
    assert not [d for d in diags if d['severity'] == 1], diags
    h_xs = hover_text(client, at(path, ok_source, 'printl(xs)', 7))
    assert 'array<0 | 1 | 2 | 3 | 4>' in h_xs, h_xs

    bad_source = (
        'main = () => {\n'
        '    printl(members(4..0))\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_source, name='bad.dewy')
    text = '\n'.join(found)
    assert "lower bound (4) cannot exceed its upper bound (0)" in text, found
