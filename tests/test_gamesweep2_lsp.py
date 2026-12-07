"""Gamesweep2 compiler fixes show cleanly in LSP."""
# Covers compiler/arithmetic_calls.dewy, compiler/checker_bodies.dewy, compiler/checker_expr.dewy, compiler/checker_global_initialization.dewy, compiler/checker_hooks.dewy, compiler/checker_idents.dewy, compiler/checker_program.dewy, compiler/checker_receivers.dewy, compiler/checker_state.dewy, compiler/checker_types.dewy, compiler/checker_unary.dewy, compiler/checker_vardecls.dewy, compiler/checks_call_errors.dewy, compiler/checks_ident_hooks.dewy, compiler/checks_member_hooks.dewy, compiler/checks_type_hooks.dewy, compiler/checks_value_hooks.dewy, compiler/decimal_ops.dewy, compiler/dewy_reader.dewy, compiler/expr_rare.dewy, compiler/member_receivers.dewy, compiler/string_membership.dewy.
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


def test_gamesweep2_fixes_in_lsp(client, tmp_path):
    # 1. Typed loop binder gives an accurate diagnostic, not loop-as-value.
    typed_loop = (
        'main = ():>void => {\n'
        '    let s = 0\n'
        '    loop frame:int64 in [0..400) { s += frame }\n'
        '    printl(s)\n'
        '}\n'
    )
    found = messages(client, tmp_path, typed_loop, name='typed_loop.dewy', later=True)
    assert any('loop bindings do not take a `:type` annotation' in m for m in found), found
    assert not any('loop used as a value' in m for m in found), found

    # 2. Exact value multiplied by a read-only decimal constant in a loop still warns.
    loop_growth = (
        'grow = (n:int64):>rational => {\n'
        '    let rate = 1.05\n'
        '    let balance = 100.0\n'
        '    loop i in [0..n) { balance *= rate }\n'
        '    balance\n'
        '}\n'
        'main = ():>void => printl(grow(3))\n'
    )
    found = messages(client, tmp_path, loop_growth, name='loop_growth.dewy', later=True)
    assert any('this exact value grows each iteration' in m for m in found), found

    # 3. Adapted decimal constants (local, module, record default) + rng(int) pass cleanly.
    ok_all = (
        'let G_DT = 0.016\n'
        'let G_G = 9.8\n'
        'Cfg:type = [dt = 0.016 drag = 0.985]\n'
        'Body:type = [x = 0.0]\n'
        'main = ():>void => {\n'
        '    let dt = 0.016\n'
        '    let drag = 0.985\n'
        '    let cfg = Cfg[]\n'
        '    let vy:float64 = 2.0\n'
        '    vy -= G_G * G_DT\n'
        '    vy *= drag\n'
        '    vy *= cfg.drag\n'
        '    let b = Body[]\n'
        '    b.x += vy * dt\n'
        '    let r = rng(1 << 100)\n'
        '    let u = r.next_float\n'
        '    printl"{b.x} {u} {drag =? 985 / 1000}"\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_all, name='ok_gamesweep2.dewy', later=False)
    assert not ok_found, ok_found
