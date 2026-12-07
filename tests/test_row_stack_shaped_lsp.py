"""Row-stacked shaped literals check cleanly and report accurate shapes in LSP."""
# Covers compiler/checks_place_updates.dewy, compiler/expr_rare.dewy,
# compiler/checker_call_queries.dewy, compiler/checker_call_convert.dewy,
# compiler/checker_expr.dewy.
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


def test_row_stack_shaped_in_lsp(client, tmp_path):
    ok_source = (
        'Box:type = [m:array<float64 length=[2 2]>]\n'
        'take = (m:array<float64 length=[2 2]>):>float64 => m[0 0]\n'
        'main = () => {\n'
        '    let m:array<float64 length=[2 2]> = [[1.0 2.0]; [3.0 4.0]]\n'
        '    let b:Box = [m=[[1.0 2.0]; [3.0 4.0]]]\n'
        '    printl(take([[1.0 2.0]; [3.0 4.0]]) flatten(m) flatten(b.m))\n'
        '}\n'
    )
    ok_path = tmp_path / 'ok.dewy'
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found
    hovered = hover_text(client, at(ok_path, ok_source, 'let m:', 4))
    assert 'float64' in hovered, hovered
    assert '__array2_rows' not in hovered, hovered

    wrong_shape = (
        'main = () => {\n'
        '    let m:array<float64 length=[2 3]> = [[1.0 2.0]; [3.0 4.0]]\n'
        '    printl(flatten(m))\n'
        '}\n'
    )
    found = messages(client, tmp_path, wrong_shape, name='wrong_shape.dewy', later=False)
    assert any('this literal has shape [2 2], but its type says [2 3]' in m for m in found), found
    assert all('__' not in m for m in found), found
