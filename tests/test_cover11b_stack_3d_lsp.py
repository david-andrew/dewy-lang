"""3-D stacked literals prove without $runtime_checks and report clean LSP diagnostics."""
# Covers compiler/nd_contract_ops.dewy, compiler/nd_contract_query.dewy,
# compiler/facts_slice_prep.dewy.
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


def test_cover11b_stack_3d_in_lsp(client, tmp_path):
    ok_source = (
        'main = ():>void => {\n'
        '    let m:array<int64 length=[2 2 2]> = [[1 2; 3 4]; [5 6; 7 8]]\n'
        '    printl(m[1 1 1])\n'
        '}\n'
    )
    ok_path = tmp_path / 'ok.dewy'
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found
    hovered = hover_text(client, at(ok_path, ok_source, 'let m:', 4))
    assert 'int64' in hovered, hovered
    assert '__array_stack' not in hovered, hovered

    mismatched = (
        'main = ():>void => {\n'
        '    let m = [[1 2; 3 4]; [5 6 7; 8 9 10]]\n'
        '    printl(flatten(m))\n'
        '}\n'
    )
    found = messages(client, tmp_path, mismatched, name='mismatched.dewy', later=True)
    assert any('every stacked array has the same shape' in m for m in found), found
    assert all('__' not in m for m in found), found
