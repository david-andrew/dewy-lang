"""LSP diagnostics, hover, and quick fixes for AoC day 4 diagnostic items (F4b, F8-F12)."""
# Covers compiler/checks_thin.dewy, compiler/checks_assign_hooks.dewy, compiler/checks_stmt_hooks.dewy,
# compiler/checker_blocks.dewy, compiler/dewy_reader.dewy, compiler/checks_ident_hooks.dewy,
# compiler/checks_hints.dewy, compiler/lsp_fixes.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path


def apply_edits(text: str, edits: list[dict]) -> str:
    lines = text.splitlines(keepends=True)

    def offset_of(pos: dict) -> int:
        line_start = sum(len(l) for l in lines[:pos['line']])
        line = lines[pos['line']]
        units = 0
        for idx, ch in enumerate(line):
            if units >= pos['character']:
                return line_start + idx
            units += len(ch.encode('utf-16-le')) // 2
        return line_start + len(line)

    spans = sorted(
        ((offset_of(e['range']['start']), offset_of(e['range']['end']), e['newText']) for e in edits),
        reverse=True,
    )
    out = text
    for start, end, new_text in spans:
        out = out[:start] + new_text + out[end:]
    return out


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_f11_unused_value_diagnostic_and_quickfix(client, tmp_path):
    source = (
        'f = (line:string) => {\n'
        '    if line.length >? 2 return error"x"\n'
        '    return 1\n'
        '}\n'
        'main = () => {\n'
        "    f'?rv' or_throw\n"
        "    f'o??v???y' or_throw\n"
        '}\n'
    )
    path = tmp_path / 'f11.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    hit = [d for d in diags if "the value of `f'?rv' or_throw` is not used: end the line with `;` to discard it" in d['message']]
    assert hit, diags
    assert '__' not in hit[0]['message'], hit
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': path.as_uri()},
        'range': hit[0]['range'],
        'context': {'diagnostics': hit},
    })
    assert actions, 'expected quick fix for unused value'
    edits = actions[0]['edit']['changes'][path.as_uri()]
    fixed = apply_edits(source, edits)
    assert "    f'?rv' or_throw;\n" in fixed, fixed


def test_f4b_falloff_path_diagnostic_in_lsp(client, tmp_path):
    source = (
        'f = (line:string) => {\n'
        '    loop size in 1..line.length {\n'
        '        if size >? 2 return size\n'
        '    }\n'
        '}\n'
        'main = () => printl\'{f"abc"}\'\n'
    )
    path = tmp_path / 'f4b.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    want = 'the `loop` at line 2 can finish when its range ends and reach the end of the function at line 5 without returning'
    hit = [d for d in diags if want in d['message']]
    assert hit, diags
    assert '__' not in hit[0]['message'], hit


def test_f9_missing_in_diagnostic_and_quickfix(client, tmp_path):
    source = (
        "color:type = 'r'|'o'|'y'|'g'|'b'|'v'\n"
        'f = (line:string) => {\n'
        '    loop size in 1.. {\n'
        '        pattern: array<color?> = [loop _ in 1..size none]\n'
        '        loop i in 0,size..int64.max and i <? line.length {\n'
        '            if i<?0 return error"impossible value for i"\n'
        '            loop i₀ 0.. and p in pattern and c in line[i..] {\n'
        '                if p is? none {}\n'
        '            }\n'
        '        }\n'
        '    }\n'
        '}\n'
        'main = () => f"abc"\n'
    )
    path = tmp_path / 'f9.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    hit = [d for d in diags if 'missing `in`: `loop i₀ in 0.. …`' in d['message']]
    assert hit, diags
    assert '__' not in hit[0]['message'], hit
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': path.as_uri()},
        'range': hit[0]['range'],
        'context': {'diagnostics': hit},
    })
    assert actions, 'expected quick fix to insert `in`'
    edits = actions[0]['edit']['changes'][path.as_uri()]
    fixed = apply_edits(source, edits)
    assert 'loop i₀ in 0.. and p in pattern' in fixed, fixed


def test_f8_scope_ended_diagnostic_in_lsp(client, tmp_path):
    source = (
        'minprogsize = (line:string) => {\n'
        '    loop size in 1..\n'
        '        pattern = [loop _ in 1..size "?"]\n'
        '        loop i in 0,size.. {}\n'
        '    return 1\n'
        '}\n'
        'main = () => printl\'{minprogsize"abc"}\'\n'
    )
    path = tmp_path / 'f8.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    want = "`size` here is not the loop variable from line 2: that loop's unbraced body ended at line 3. The global `size(path)` needs arguments."
    hit = [d for d in diags if want in d['message']]
    assert hit, diags
    assert '__' not in hit[0]['message'], hit


def test_f10_dead_let_warnings_in_lsp(client, tmp_path):
    source = (
        "color:type = 'r'|'o'|'y'|'g'|'b'|'v'\n"
        'f = (line:string) => {\n'
        '    loop c in line {\n'
        "        if c =? '?' let c = none\n"
        "        if c isnt? color and c isnt? none return error'unexpected value in line: {c}'\n"
        '    }\n'
        '    return 0\n'
        '}\n'
        'main = () => printl\'{f"abc" or_throw}\'\n'
    )
    path = tmp_path / 'f10.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    want = "this `let c` ends with the `if` and is never read; to choose a value, write `c2 = if c =? '?' none else c`"
    hit = [d for d in diags if want in d['message'] and d['severity'] == 2]
    assert hit, diags
    assert '__' not in hit[0]['message'], hit

    clean = (
        'main = () => {\n'
        '    let _ignored = 1\n'
        '    if true let _also = 2\n'
        '    let unused_val = 3\n'
        '    if true let dead_in_if = 4\n'
        '    printl("ok")\n'
        '}\n'
    )
    path2 = tmp_path / 'f10_clean.dewy'
    path2.write_text(clean)
    diags2 = client.set_text(path2.as_uri(), clean, 1)
    msgs2 = [d['message'] for d in diags2 if d['severity'] == 2]
    assert any('this `let dead_in_if` ends with the `if` and is never read' in m for m in msgs2), msgs2
    assert any("'unused_val' is given a value here but never used" in m for m in msgs2), msgs2
    assert not any('_ignored' in m or '_also' in m for m in msgs2), msgs2
