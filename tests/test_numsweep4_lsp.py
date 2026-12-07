"""numsweep4 float soundness diagnostics show cleanly in LSP."""
# Covers compiler/float_ops.dewy.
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


def test_numsweep4_diagnostics_in_lsp(client, tmp_path):
    match_nan = (
        'f = (k:int64 x:float64):>float64 => {\n'
        '    $no_nan\n'
        '    let y:float64 = match k {\n'
        '        <1> => x\n'
        '        _ => 0.0\n'
        '    }\n'
        '    y\n'
        '}\n'
        'main = () => {\n'
        '    let g = @f\n'
        '    printl(g(1 float64.nan))\n'
        '}\n'
    )
    found = messages(client, tmp_path, match_nan, name='match_nan.dewy', later=True)
    assert any('is not NaN under `$no_nan`' in m for m in found), found

    f32_narrow = (
        'f = (x:float64):>int64 => {\n'
        '    if x >=? 3.4e38 and x <=? 3.5e38 {\n'
        '        let y:float32 = float32(x)\n'
        '        return int64(clamp(y - y float32(-10.0) float32(10.0)))\n'
        '    }\n'
        '    0\n'
        '}\n'
        'main = () => printl(f(3.5e38))\n'
    )
    found = messages(client, tmp_path, f32_narrow, name='f32_narrow.dewy', later=True)
    assert any('could be NaN' in m for m in found), found

    f32_arith = (
        'f = (x:float32):>float32 => {\n'
        '    $no_inf\n'
        '    if float32(-3.0e38) <=? x and x <=? float32(3.0e38) { return x + x }\n'
        '    float32(0.0)\n'
        '}\n'
        'main = () => printl(f(float32(3.0e38)))\n'
    )
    found = messages(client, tmp_path, f32_arith, name='f32_arith.dewy', later=True)
    assert any('does not overflow under `$no_inf`' in m for m in found), found

    transmute_nan = (
        'f = (u:uint64):>float64 => {\n'
        '    $no_nan\n'
        '    u transmute float64\n'
        '}\n'
        'main = () => printl(f(0x7ff8000000000000))\n'
    )
    found = messages(client, tmp_path, transmute_nan, name='transmute_nan.dewy', later=True)
    assert any('is not NaN under `$no_nan`' in m for m in found), found

    loop_inf = (
        'f = (k:int64 x:float64):>float64 => {\n'
        '    $no_inf\n'
        '    let y = x\n'
        '    if y not=? y { return 0.0 }\n'
        '    loop i in [0..k) { y = 1.0 }\n'
        '    y\n'
        '}\n'
        'main = () => {\n'
        '    let g = @f\n'
        '    printl(g(0 float64.inf))\n'
        '}\n'
    )
    found = messages(client, tmp_path, loop_inf, name='loop_inf.dewy', later=True)
    assert any('is finite under `$no_inf`' in m for m in found), found

    ok_source = (
        'safe_match = (k:int64 x:float64):>float64 => {\n'
        '    $no_nan\n'
        '    $no_inf\n'
        '    if not is_finite(x) { return 0.0 }\n'
        '    match k {\n'
        '        <1> => x\n'
        '        _ => 1.0\n'
        '    }\n'
        '}\n'
        'safe_f32 = (x:float64):>float32 => {\n'
        '    $no_nan\n'
        '    $no_inf\n'
        '    if -3.4e38 <=? x and x <=? 3.4e38 { return float32(x) }\n'
        '    float32(0.0)\n'
        '}\n'
        'main = () => {\n'
        '    let g = @safe_match\n'
        '    printl(g(1 2.5) safe_f32(3.5))\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_source, name='ok_numsweep4.dewy', later=False)
    assert not ok_found, ok_found
