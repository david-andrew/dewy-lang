"""LSP diagnostics and hover for timepath: Duration inference and unit shadow warnings."""
# Covers compiler/decimal_ops.dewy, compiler/dewy_reader.dewy,
# compiler/checker_vardecls.dewy, compiler/checker_hooks.dewy,
# compiler/checker_global_initialization.dewy, compiler/expr_rare.dewy,
# compiler/checks_type_hooks.dewy, compiler/unit_rare.dewy,
# compiler/binary_operator_checks.dewy, compiler/checker_expr.dewy,
# compiler/ide_text.dewy, compiler/lsp_text.dewy, compiler/source_warnings.dewy.
import pytest

from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.test_core_editor_diagnostic_help import messages


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_unit_shadow_warning_in_lsp_diagnostics_and_hover(client, tmp_path):
    source = (
        'from units import (m)\n'
        'from_param = (s: int) => printl(0s)\n'
        'main = () => {\n'
        '    loop s in [1 2] {\n'
        '        printl(0s)\n'
        '        printl(2 * s)\n'
        '    }\n'
        '    let m = 3\n'
        '    printl(5m)\n'
        '    printl(2 * m)\n'
        '    from_param(7)\n'
        '}\n'
    )
    path = tmp_path / 'unit_shadow.dewy'
    path.write_text(source, encoding='utf-8')
    diags = client.set_text(path.as_uri(), source, 1)
    warnings = [d for d in diags if d.get('severity') == 2]
    msgs = [d['message'] for d in warnings]
    assert '`s` here is your loop variable, not seconds; rename it' in msgs, diags
    assert '`s` here is your parameter, not seconds; rename it' in msgs, diags
    assert '`m` here is your local variable, not metres; rename it' in msgs, diags
    assert len(warnings) == 3, diags

    # Hover on the shadowed unit token `s` in `printl(0s)` inside loop (and on `0`).
    loop_hover_s = hover_text(client, at(path, source, '0s', 1, 1))
    assert '`s` here is your loop variable, not seconds; rename it' in loop_hover_s, loop_hover_s
    assert 's: int' in loop_hover_s, loop_hover_s
    loop_hover_0 = hover_text(client, at(path, source, '0s', 0, 1))
    assert '`s` here is your loop variable, not seconds; rename it' in loop_hover_0, loop_hover_0

    # Hover on the shadowed unit token `s` in `from_param`.
    param_hover = hover_text(client, at(path, source, '0s', 1, 0))
    assert '`s` here is your parameter, not seconds; rename it' in param_hover, param_hover

    # Hover on the shadowed unit token `m` in `5m`.
    local_hover = hover_text(client, at(path, source, '5m', 1, 0))
    assert '`m` here is your local variable, not metres; rename it' in local_hover, local_hover
    assert 'm: int' in local_hover, local_hover

    # Ordinary uses do not carry a shadow warning in hover.
    plain_hover = hover_text(client, at(path, source, '2 * s', 4, 0))
    assert 'not seconds' not in plain_hover, plain_hover


def test_duration_zero_inference_clean_in_lsp(client, tmp_path):
    source = (
        'Acc:type = [total = 0s]\n'
        'main = () => {\n'
        '    let t0 = instant"2026-01-01T00:00:00Z"\n'
        '    let d = instant"2026-01-01T00:30:00Z" - t0\n'
        '    let total = 0s\n'
        '    loop x in [d d] {\n'
        '        total = total + x\n'
        '    }\n'
        '    let r = [total = 0s]\n'
        '    r.total += d\n'
        '    let a = Acc[]\n'
        '    a.total += d\n'
        '    printl(total r.total a.total)\n'
        '}\n'
    )
    found = messages(client, tmp_path, source, name='dur_ok.dewy', later=False)
    assert not found, found
    path = tmp_path / 'dur_ok.dewy'
    hover = hover_text(client, at(path, source, 'printl(total', 7, 0))
    assert 'Duration' in hover, hover


def test_path_relative_to_in_lsp(client, tmp_path):
    source = (
        'main = () => {\n'
        '    let rel = p"/a/b/c".relative_to(p"/a")\n'
        '    match rel {\n'
        '        ok: Path => printl(ok)\n'
        '        <PathEscape> => printl("escape")\n'
        '    }\n'
        '}\n'
    )
    found = messages(client, tmp_path, source, name='rel_ok.dewy', later=False)
    assert not found, found
    path = tmp_path / 'rel_ok.dewy'
    hover = hover_text(client, at(path, source, 'relative_to', 2, 0))
    assert 'Path' in hover and 'PathEscape' in hover, hover
