"""LSP diagnostics, hover, and quick fixes for AoC day 4 diagnostic items (F4b, F8-F12)."""
# Covers compiler/checks_thin.dewy, compiler/checks_assign_hooks.dewy, compiler/checks_stmt_hooks.dewy,
# compiler/checker_blocks.dewy, compiler/dewy_reader.dewy, compiler/checks_ident_hooks.dewy,
# compiler/checks_hints.dewy, compiler/panic_inventory.dewy, compiler/directive_ops.dewy, compiler/lsp_fixes.dewy.
import re
import subprocess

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


INTERNAL_LEAK = re.compile(
    r'__[A-Za-z0-9_]+'
    r'|\b(?:open_range_value|open_range_iter|range_cursor|range_iter|range_indices|pick_slice|put_slice|string_slice|string_index|array2_rows|array_stack|map_entry_present|pool_index)\b'
    r'|lib/[^\s)]*\.(?:jo|dewy):\d+'
)


def test_f12_no_internal_names_in_obligation_corpus(client, tmp_path):
    t4 = (
        "color:type = 'r'|'o'|'y'|'g'|'b'|'v'\n"
        'f = (line:string) => {\n'
        '    loop size in 1.. {\n'
        '        pattern: array<color?> = [loop _ in 1..size none]\n'
        '        loop i in 0,size.. and i <? line.length {\n'
        '            $runtime_assert i>=?0\n'
        '            loop p in pattern and c in line[i..] {}\n'
        '        }\n'
        '    }\n'
        '}\n'
        'main = () => f"abc"\n'
    )
    path = tmp_path / 't4.dewy'
    path.write_text(t4)
    diags = client.set_text(path.as_uri(), t4, 1)
    if not diags:
        # Panic obligations are reported by the idle lowering pass's second publishDiagnostics.
        while True:
            msg = client.receive()
            if msg.get('method') == 'textDocument/publishDiagnostics' and msg.get('params', {}).get('uri') == path.as_uri():
                diags = msg['params']['diagnostics']
                break
    hit = [d for d in diags if 'the open range `0,size..` could run past int64' in d['message']]
    assert hit, diags
    for d in diags:
        assert not INTERNAL_LEAK.search(d['message']), d['message']

    compiler = str(compiler_path())
    corpus = {
        'open_range': t4,
        'open_range_runtime_obligations': '$runtime_checks\n' + t4,
        'string_index': 'f = (s:string i:int64) => s[i]\nmain = () => printl(f("abc" 1))\n',
        'string_slice': 'f = (s:string i:int64) => s[i..]\nmain = () => printl(f("abc" 1))\n',
        'array_slice': 'f = (xs:array<int64> a:int64 b:int64) => xs[a..b]\nmain = () => printl(f([1 2 3] 0 1))\n',
        'unpack': 'f = (xs:array<int64>) => { let [a b] = xs; a + b }\nmain = () => printl(f([1 2]))\n',
        'dict_update': 'f = (d:dict<string int64> k:string) => { let m = d; m[k] += 1; m }\nmain = () => printl(f(["a" -> 1] (if args().length >? 0 "b" else "a")))\n',
        'set_pop': 'f = (s:set<int64>) => { let t = s; t.pop }\nmain = () => printl(f([1 2]))\n',
        'stack_rows': 'f = (a:array<int64> b:array<int64>) => [a; b]\nmain = () => printl(f([1] [2 3]))\n',
        'int_power': 'f = (a:int64 b:int64) => a ^ b\nmain = () => printl(f(2 3))\n',
        'bulletproof_assert': (
            '$bulletproof\n'
            'checked = (x:int64):>int64 => {\n'
            '    $no_hidden_costs=false\n'
            '    $runtime_assert x >? 0\n'
            '    x\n'
            '}\n'
            'relay = (x:int64):>(int64 | OutOfMemory) & no blocks => checked(x)\n'
            'main = () => {\n'
            '    $bulletproof=false\n'
            '    printl(relay(3) or_throw)\n'
            '}\n'
        ),
        'no_panics_open_range': (
            '$runtime_checks\n'
            'f = (line:string):>void & no panics => {\n'
            '    loop size in 1.. {\n'
            '        loop i in 0,size.. and i <? line.length {\n'
            '            if i >? 10 return\n'
            '        }\n'
            '    }\n'
            '}\n'
            'main = () => f("abc")\n'
        ),
    }
    checked_count = 0
    for idx, (name, src) in enumerate(corpus.items()):
        p = tmp_path / f'case_{idx}.dewy'
        p.write_text(src)
        cmd = [compiler, 'check', '--obligations', str(p)] if 'obligations' in name else [compiler, 'check', str(p)]
        res = subprocess.run(cmd, text=True, capture_output=True, timeout=60)
        combined = res.stdout + '\n' + res.stderr
        assert combined.strip(), f'expected diagnostic/obligation output for {name}'
        m = INTERNAL_LEAK.search(combined)
        assert not m, f'internal leak {m.group(0)!r} in {name}:\n{combined}'
        checked_count += 1
    assert checked_count == len(corpus)
