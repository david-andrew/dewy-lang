"""Parse error for `;` between match arms points at `;` in LSP diagnostics."""
# Covers compiler/dewy_reader.dewy.
from tests.test_core_editor_features import Client, compiler_path
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_match_semicolon_error_points_at_semicolon_in_lsp(client, tmp_path):
    source = (
        "hex_val = (c:char):>int => match c {\n"
        "    '0' => 0; '1' => 1; '2' => 2\n"
        "    _ => 0\n"
        "}\n"
        "main = () => printl(hex_val('1'))\n"
    )
    path = tmp_path / 'match_semi.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    assert diags, 'expected parse diagnostic'
    hit = [d for d in diags if 'unexpected `;` in `match` arms' in d['message']]
    assert hit, diags
    start = hit[0]['range']['start']
    assert start['line'] == 1, hit
    assert start['character'] == 12, hit
