"""N-D new-axis, axis-reduction, and diag diagnostics show cleanly in LSP."""
# Covers compiler/nd_contract_query.dewy, compiler/nd_contract_ops.dewy, compiler/float_ops.dewy.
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


def test_numsweep_diagnostics_in_lsp(client, tmp_path):
    new_axis_bad = (
        'main = () => {\n'
        '    a = [1 2; 3 4]\n'
        '    xs = a[.. .. .. new]\n'
        '    printl(xs.length)\n'
        '}\n'
    )
    found = messages(client, tmp_path, new_axis_bad, name='new_axis_bad.dewy', later=True)
    assert any('a.length.length >=? 3' in m for m in found), found

    min_empty_bad = (
        'main = () => {\n'
        '    m = zeros(0 3)\n'
        '    printl(min(m 0))\n'
        '}\n'
    )
    found = messages(client, tmp_path, min_empty_bad, name='min_empty_bad.dewy', later=True)
    assert any('m.length[0] >? 0' in m for m in found), found

    diag_bad = (
        'main = () => {\n'
        '    m = zeros(2 3 4)\n'
        '    printl(m.diag())\n'
        '}\n'
    )
    found = messages(client, tmp_path, diag_bad, name='diag_bad.dewy', later=True)
    assert any('m.length.length =? 2' in m for m in found), found

    ok_source = (
        'main = () => {\n'
        '    a = ["a" "b"; "c" "d"]\n'
        '    xs = a[new .. ..] .=? ["b"]\n'
        '    m:array<float64 length=[2 3]> = [1.0 2.0 3.0; 4.0 5.0 6.0]\n'
        '    mu = mean(m 0)\n'
        '    c = m .- mu[new ..]\n'
        '    printl(xs[0 0 1] c[0 0])\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found
