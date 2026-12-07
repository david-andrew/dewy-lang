"""N-D boolean-mask diagnostics show cleanly in LSP diagnostics and hover."""
# Covers compiler/index_operand_checks.dewy, compiler/checks_index_hooks.dewy,
# compiler/checks_assign_hooks.dewy, compiler/checker_index_writebacks.dewy,
# compiler/checks_place_updates.dewy, compiler/checks_call_errors.dewy,
# compiler/facts_routes.dewy, compiler/nd_contract_query.dewy,
# compiler/nd_contract_ops.dewy.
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


def test_ndmask_diagnostics_in_lsp(client, tmp_path):
    mismatch_read = (
        'main = () => {\n'
        '    let a = [1 2; 3 4]\n'
        '    let m = [true false true; false true false]\n'
        '    printl(a[m])\n'
        '}\n'
    )
    found = messages(client, tmp_path, mismatch_read, name='mismatch_read.dewy', later=True)
    assert any("mask shape [2 3] does not match `a`'s shape [2 2]" in m for m in found), found

    unproven_update = (
        'bump = (@a:array<float64 length=[_ _]> m:array<bool length=[_ _]>):>void => {\n'
        '    a[m] .+= 1.0\n'
        '}\n'
        'main = () => {\n'
        '    let a:array<float64 length=[2 2]> = [1.0 2.0; 3.0 4.0]\n'
        '    bump(@a a .>? 2.0)\n'
        '}\n'
    )
    found = messages(client, tmp_path, unproven_update, name='unproven_update.dewy', later=True)
    assert any('m.length[0] =? a.length[0]' in m for m in found), found

    mixed = (
        'main = () => {\n'
        '    let a = [1 2; 3 4]\n'
        '    let m = [true false; false true]\n'
        '    printl(a[m 0])\n'
        '}\n'
    )
    found = messages(client, tmp_path, mixed, name='mixed.dewy', later=False)
    assert any('a boolean mask cannot be combined with other indices in one subscript' in m for m in found), found

    wrong_type = (
        'main = () => {\n'
        '    let a = [1 2; 3 4]\n'
        '    let m = [true false; false true]\n'
        '    a[m] = "bad"\n'
        '}\n'
    )
    found = messages(client, tmp_path, wrong_type, name='wrong_type.dewy', later=False)
    assert any('cannot assign string to masked elements' in m for m in found), found

    compound = (
        'main = () => {\n'
        '    let a = [1 2; 3 4]\n'
        '    let m = [true false; false true]\n'
        '    a[m] += 1\n'
        '}\n'
    )
    found = messages(client, tmp_path, compound, name='compound.dewy', later=False)
    assert any('compound assignment to picked elements' in m for m in found), found

    ok_source = (
        'main = () => {\n'
        '    let img:array<float64 length=[2 2]> = [1.0 5.0; 8.0 2.0]\n'
        '    let mask = img .>=? 3.0\n'
        '    let sel = img[mask]\n'
        '    img[mask] .+= 1.0\n'
        '    printl(sel img[mask])\n'
        '}\n'
    )
    ok_path = tmp_path / 'ok.dewy'
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found
    hovered = hover_text(client, at(ok_path, ok_source, 'sel = img[mask]', 0))
    assert 'array<float64>' in hovered, hovered
