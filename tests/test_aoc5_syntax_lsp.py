"""LSP diagnostics and hover for AoC day 5 syntax items (F1-F4, F6, F7, F11)."""
# Covers compiler/dewy_reader.dewy, compiler/dewy_layout.dewy, compiler/expr_rare.dewy,
# compiler/struct_construction.dewy, compiler/checks_hints.dewy, compiler/checks_ident_hooks.dewy,
# compiler/spelling.dewy, compiler/checks_imports.dewy, compiler/checker_type_names.dewy,
# compiler/index_operand_checks.dewy, compiler/checker_exprstmts.dewy, compiler/checks_thin.dewy,
# compiler/checks_assign_hooks.dewy, compiler/checker_sinks.dewy, compiler/checks_place_updates.dewy,
# compiler/checks_stmt_hooks.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def _hover(client, path, pos):
    res = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': pos,
    })
    return None if res is None else res['contents']['value']


@pytest.mark.parametrize('name,source,want,forbidden', [
    (
        'f2_record_field.dewy',
        'main = () => {\n    let s = [\n        digits = []\n        n = 1\n    ]\n    printl(s.n)\n}\n',
        "cannot infer record field 'digits'; annotate the field, e.g. `digits:array<T> = []`",
        ('__', 'Array'),
    ),
    (
        'f3_array_empty.dewy',
        'main = () => {\n    digits = array[]\n    printl(digits.length)\n}\n',
        "cannot infer the type of 'digits'",
        ('__', 'Array'),
    ),
    (
        'f3_hidden_type.dewy',
        'main = () => {\n    let x:Sett = 1\n    printl(x)\n}\n',
        "unknown type 'Sett'",
        ('__', "'Set'", 'Array', 'did you mean'),
    ),
    (
        'f6_result_colon.dewy',
        'Digits:type = array<int length>=?1>\nas_number = (digits:Digits) => digits.length\nmul = (digits:Digits x:int):Digits => as_number(digits) * x\nmain = () => printl(mul([1] 2))\n',
        'a result type is written `):>Digits`',
        ('__', 'slice is a range'),
    ),
    (
        'f11_lambda_assign.dewy',
        'main = () => {\n    actions:array<():>void> => []\n}\n',
        'did you mean `actions:array<():>void> = []`?',
        ('__', 'main returns void'),
    ),
])
def test_aoc5_diagnostics_and_hover_in_lsp(client, tmp_path, name, source, want, forbidden):
    path = tmp_path / name
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    errs = [d for d in diags if d['severity'] == 1]
    hit = [d for d in errs if want in d['message']]
    assert hit, (name, diags)
    for bad in forbidden:
        assert bad not in hit[0]['message'], (name, hit[0]['message'])
    hover = _hover(client, path, hit[0]['range']['start'])
    assert hover is not None and want in hover, (name, hover, hit[0])
    for bad in forbidden:
        assert bad not in hover, (name, hover)


def test_aoc5_valid_features_hover_in_lsp(client, tmp_path):
    source = (
        'f = (x:int):>int => x\n'
        'g = (x:int):>int => x + 1\n'
        'bksps = (digits:array<int length>?0>) => if digits.length =? 1 [0] else digits[1..]\n'
        'main = () => {\n'
        '    let s = [\n'
        '        current:array<int> = []\n'
        '        size = () => current.length\n'
        '    ]\n'
        '    let xs = array[]\n'
        '    xs.push(1)\n'
        '    let actions = [\n'
        "        loop line in ['a' 'b'] {\n"
        "            if 'a' in? line @f\n"
        "            if 'b' in? line @g\n"
        '        }\n'
        '    ]\n'
        '    printl(s.size + xs.length + actions.length + bksps([1 2]).length)\n'
        '}\n'
    )
    path = tmp_path / 'valid.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    assert [d for d in diags if d['severity'] == 1] == [], diags
    h_xs = _hover(client, path, position(source, 'xs.push(1)', 0))
    assert h_xs is not None and 'array<int>' in h_xs, h_xs
    h_cur = _hover(client, path, position(source, 'current.length', 0))
    assert h_cur is not None and 'array<int>' in h_cur, h_cur
