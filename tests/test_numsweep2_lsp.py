"""numsweep2 diagnostics show cleanly in LSP with user-facing messages."""
# Covers compiler/facts_library.dewy, compiler/facts_slice_prep.dewy,
# compiler/facts_text.dewy, compiler/facts_capture.dewy, compiler/facts_forks.dewy,
# compiler/facts_routes.dewy, compiler/coerce_expression.dewy, compiler/refine_rare.dewy, compiler/refine_ops.dewy,
# compiler/lower_group.dewy, compiler/nd_contract_ops.dewy, compiler/nd_contract_query.dewy,
# compiler/checks_call_errors.dewy, compiler/explicit_conversions.dewy,
# compiler/binary_operator_checks.dewy, compiler/float_ops.dewy.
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


def test_numsweep2_diagnostics_in_lsp(client, tmp_path):
    mean_empty = (
        'main = () => {\n'
        '    xs:array<int> = []\n'
        '    printl(mean(xs))\n'
        '}\n'
    )
    found = messages(client, tmp_path, mean_empty, name='mean_empty.dewy', later=True)
    assert any('`xs` is empty' in m for m in found), found

    mean_axis_empty = (
        'main = () => {\n'
        '    m = zeros(0 3)\n'
        '    printl(mean(m 0))\n'
        '}\n'
    )
    found = messages(client, tmp_path, mean_axis_empty, name='mean_axis_empty.dewy', later=True)
    assert any('m.length[0] >? 0' in m for m in found), found

    slice_assign_bad = (
        'main = () => {\n'
        '    m = zeros(2 3)\n'
        '    v = [1.0 2.0 3.0]\n'
        '    m[0 [..]] = v\n'
        '    printl(m)\n'
        '}\n'
    )
    found = messages(client, tmp_path, slice_assign_bad, name='slice_assign_bad.dewy', later=True)
    assert any('cannot assign array<rational> to a slice of array<float64 length=[…]>' in m for m in found), found
    assert all('__nd_slice_set' not in m and '__NDAxis' not in m for m in found), found

    float_clamp_nan = (
        'bad = (x:float64):>int64 => int64(clamp(x 0.0 3.0))\n'
        'main = () => printl(bad(1.0))\n'
    )
    found = messages(client, tmp_path, float_clamp_nan, name='float_clamp_nan.dewy', later=True)
    assert any('could be NaN' in m for m in found), found

    ok_source = (
        'ols = (X:array<float64 length=[n p]> y:array<float64 length=[n]>):>array<float64 length=[p]> | Singular => {\n'
        '    Xt = transpose(X)\n'
        '    solve(Xt * X Xt * y)\n'
        '}\n'
        'main = ():>void | Singular => {\n'
        '    X:array<float64 length=[3 2]> = [1.0 1.0; 1.0 2.0; 1.0 3.0]\n'
        '    y:array<float64 length=[3]> = [3.0 5.0 7.0]\n'
        '    c = ols(X y) or_throw\n'
        '    idx = argsort(y)\n'
        '    m = [1.0 2.0; 3.0 4.0]\n'
        '    p = m * m\n'
        '    rows = csv_rows("a,b\\n1,2\\n")\n'
        '    if rows.length <=? 1 return\n'
        '    data = zeros(rows.length - 1 rows[0].length)\n'
        '    x:float64 = 2.7\n'
        '    if x =? x {\n'
        '        b = clamp(floor(x) 0.0 3.0)\n'
        '        printl(c[0] y[idx[0]] p[0 0] col(data 0)[0] int64(b))\n'
        '    }\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_source, name='ok_numsweep2.dewy', later=False)
    assert not ok_found, ok_found
