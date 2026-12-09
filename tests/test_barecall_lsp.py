"""Bare zero-argument calls work in every position and offer `@name` help in LSP hover."""
# Covers compiler/call_shape_queries.dewy, compiler/call_wait_inference.dewy,
# compiler/callable_checks.dewy, compiler/checker_call_queries.dewy,
# compiler/checker_call_resolve.dewy, compiler/checker_expr.dewy,
# compiler/checker_store_checks.dewy, compiler/checker_type_apply.dewy,
# compiler/checks_assign_hooks.dewy, compiler/checks_call_errors.dewy,
# compiler/checks_compare_hints.dewy, compiler/checks_ident_hooks.dewy,
# compiler/checks_place_updates.dewy, compiler/coerce_expression.dewy.
import pytest

from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, at, compiler_path, hover_text


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_barecall_positions_and_hover_diagnostics(client, tmp_path):
    ok_source = (
        'd_line = ():>int => 42\n'
        'd_cat = (a:int b:int):>int => a + b\n'
        'take_arr = (xs:array<int>):>int64 => xs.length\n'
        'main = () => {\n'
        '    let x = d_cat(1 d_line)\n'
        '    let y = take_arr([d_line])\n'
        '    printl"{x} {y}"\n'
        '}\n'
    )
    ok_path = tmp_path / 'ok.dewy'
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found
    hovered_ok = hover_text(client, at(ok_path, ok_source, 'd_cat(1 d_line)', 8))
    assert 'd_line' in hovered_ok and 'int' in hovered_ok, hovered_ok

    arg_source = (
        'd_line = ():>int64 => 42\n'
        'apply = (f:(():>int64)):>int64 => f()\n'
        'main = () => printl(apply(d_line))\n'
    )
    arg_path = tmp_path / 'arg.dewy'
    arg_diags = client.set_text(arg_path.as_uri(), arg_source, 1)
    arg_err = [d for d in arg_diags if d.get('severity', 1) == 1]
    assert len(arg_err) == 1, arg_diags
    assert "argument 'f' expects (():>int64), found int64" in arg_err[0]['message'], arg_err
    assert 'write `@d_line` for the function itself' in arg_err[0]['message'], arg_err
    hovered_arg = hover_text(client, at(arg_path, arg_source, 'apply(d_line)', 6))
    assert "argument 'f' expects (():>int64), found int64" in hovered_arg, hovered_arg
    assert 'write `@d_line` for the function itself' in hovered_arg, hovered_arg
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': arg_path.as_uri()},
        'range': arg_err[0]['range'],
        'context': {'diagnostics': arg_err},
    })
    assert any('Write `@d_line` for the function itself' in a.get('title', '') for a in actions), actions

    let_source = (
        'd_line = ():>int64 => 42\n'
        'main = () => {\n'
        '    let f:(():>int64) = d_line\n'
        '    printl(f)\n'
        '}\n'
    )
    let_path = tmp_path / 'let.dewy'
    let_diags = client.set_text(let_path.as_uri(), let_source, 1)
    let_err = [d for d in let_diags if d.get('severity', 1) == 1]
    assert len(let_err) == 1, let_diags
    assert 'type mismatch: expected (():>int64), found int64' in let_err[0]['message'], let_err
    assert 'write `@d_line` for the function itself' in let_err[0]['message'], let_err
    hovered_let = hover_text(client, at(let_path, let_source, '= d_line', 2))
    assert 'type mismatch: expected (():>int64), found int64' in hovered_let, hovered_let
    assert 'write `@d_line` for the function itself' in hovered_let, hovered_let

    local_source = (
        'd_line = ():>int64 => 42\n'
        'apply = (f:(():>int64)):>int64 => f()\n'
        'main = () => {\n'
        '    let g = @d_line\n'
        '    printl(apply(g))\n'
        '}\n'
    )
    local_path = tmp_path / 'local.dewy'
    local_diags = client.set_text(local_path.as_uri(), local_source, 1)
    local_err = [d for d in local_diags if d.get('severity', 1) == 1]
    assert len(local_err) == 1, local_diags
    hovered_local = hover_text(client, at(local_path, local_source, 'apply(g)', 6))
    assert "argument 'f' expects (():>int64), found int64" in hovered_local, hovered_local
    assert 'write `@g` for the function itself' in hovered_local, hovered_local

    needs_args_source = (
        'double = (x:int):>int => x * 2\n'
        'apply = (f:(x:int:>int) x:int):>int => f(x)\n'
        'main = () => printl(apply(double 5))\n'
    )
    needs_path = tmp_path / 'needs.dewy'
    needs_diags = client.set_text(needs_path.as_uri(), needs_args_source, 1)
    needs_err = [d for d in needs_diags if d.get('severity', 1) == 1]
    assert len(needs_err) == 1, needs_diags
    hovered_needs = hover_text(client, at(needs_path, needs_args_source, 'apply(double 5)', 6))
    assert "'double' is a function: write `@double` for the function itself" in hovered_needs, hovered_needs
