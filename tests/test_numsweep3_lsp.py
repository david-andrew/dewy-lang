"""numsweep3 diagnostics show cleanly in LSP with user-facing messages."""
# Covers compiler/float_ops.dewy, compiler/array_element_conversion.dewy,
# compiler/coercion_queries.dewy, compiler/coerce_expression.dewy,
# compiler/checker_call_resolve.dewy, compiler/nd_contract_query.dewy,
# compiler/nd_contract_ops.dewy.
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


def test_numsweep3_diagnostics_in_lsp(client, tmp_path):
    sub_nan = (
        'f = (a:float64 b:float64):>int64 => {\n'
        '    if a >=? -10.0 and a <=? 10.0 { return int64(a - clamp(b -10.0 10.0)) }\n'
        '    0\n'
        '}\n'
        'main = () => printl(f(1.0 float64.nan))\n'
    )
    found = messages(client, tmp_path, sub_nan, name='sub_nan.dewy', later=True)
    assert any('could be NaN' in m for m in found), found

    uplus_nan = (
        'f = (x:float64):>float64 => {\n'
        '    $no_nan\n'
        '    let y = (+x)\n'
        '    y\n'
        '}\n'
        'main = () => {\n'
        '    let g = @f\n'
        '    printl(g(float64.nan))\n'
        '}\n'
    )
    found = messages(client, tmp_path, uplus_nan, name='uplus_nan.dewy', later=True)
    assert any('is not NaN under `$no_nan`' in m for m in found), found

    round_noinf_nan = (
        'f = (x:float64):>int64 => {\n'
        '    $no_inf\n'
        '    if not x.is_inf() {\n'
        '        let y = clamp(x -10.0 10.0)\n'
        '        return int64(round(y))\n'
        '    }\n'
        '    0\n'
        '}\n'
        'main = () => {\n'
        '    let g = @f\n'
        '    printl(g(float64.nan))\n'
        '}\n'
    )
    found = messages(client, tmp_path, round_noinf_nan, name='round_noinf_nan.dewy', later=True)
    assert any('could be NaN' in m for m in found), found

    i64_unbounded = (
        'mul = (a:array<int64 length=[n k]> b:array<int64 length=[k m]>):>array<int64 length=[n m]> => a * b\n'
        'main = () => {\n'
        '    a:array<int64 length=[2 2]> = [1 2; 3 4]\n'
        '    printl(mul(a a)[0 0])\n'
        '}\n'
    )
    found = messages(client, tmp_path, i64_unbounded, name='i64_unbounded.dewy', later=True)
    assert any('cannot prove matrix product `a * b` fits in int64' in m for m in found), found

    ok_source = (
        'Small:type = int64<x => -1000 <=? x and x <=? 1000>\n'
        'mul_small = (a:array<Small length=[2 3]> b:array<Small length=[3 2]>):>array<int64 length=[2 2]> => a * b\n'
        'sub_ok = (a:float64 b:float64):>int64 => {\n'
        '    if a >=? -10.0 and a <=? 10.0 and b =? b { return int64(a - clamp(b -10.0 10.0)) }\n'
        '    0\n'
        '}\n'
        'main = () => {\n'
        '    a:array<int64 length=[2 2]> = [1 2; 3 4]\n'
        '    b:array<int64 length=[2 2]> = [5 6; 7 8]\n'
        '    f1 = fill(int64(3) 2 2)\n'
        '    sa:array<Small length=[2 3]> = [1 2 3; 4 5 6]\n'
        '    sb:array<Small length=[3 2]> = [1 2; 3 4; 5 6]\n'
        '    printl(sub_ok(5.0 2.0) (a * b)[0 0] (f1 * f1)[0 0] mul_small(sa sb)[0 0])\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_source, name='ok_numsweep3.dewy', later=False)
    assert not ok_found, ok_found
