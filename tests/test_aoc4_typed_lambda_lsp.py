"""Semantic tokens and hover for bare typed lambda parameters (`line:string => ...`)."""
from tests.test_core_editor_features import Client, compiler_path


SEM_TYPES = ['namespace', 'type', 'struct', 'enum', 'parameter', 'variable', 'property', 'enumMember', 'function', 'method']


def _decode_tokens(text: str, data: list[int]) -> list[tuple[str, str]]:
    lines = text.splitlines()
    out = []
    line = 0
    ch = 0
    for i in range(0, len(data), 5):
        dl, dc, length, ttype, _mods = data[i:i + 5]
        line += dl
        ch = dc if dl else ch + dc
        word = lines[line][ch:ch + length]
        out.append((word, SEM_TYPES[ttype]))
    return out


def test_bare_typed_lambda_semantic_tokens_and_hover(tmp_path):
    source = tmp_path / 'main.dewy'
    text = '''f = line:string => line.length
g = line:string :> int64 => line.length + 1
apply = (fn_:(x:int64:>int64) v:int64):>int64 => fn_(v)
main = ():>void => {
    printl'{f"abc"}'
    printl'{g"ab"}'
    printl'{apply(n:int64 => n + 1 5)}'
}
'''
    source.write_text(text)
    client = Client(compiler_path(), tmp_path)
    try:
        client.set_text(source.as_uri(), text, 1)
        data = client.request('textDocument/semanticTokens/full', {'textDocument': {'uri': source.as_uri()}})['data']
        toks = _decode_tokens(text, data)
        assert ('f', 'function') in toks, toks
        assert ('line', 'parameter') in toks, toks
        assert ('string', 'type') in toks, toks
        assert ('g', 'function') in toks, toks
        assert ('n', 'parameter') in toks, toks

        # Hover on top-level bare typed parameter declaration and use, and function name
        hf = client.request('textDocument/hover', {'textDocument': {'uri': source.as_uri()}, 'position': {'line': 0, 'character': 0}})
        assert hf and 'string' in hf['contents']['value'], hf
        hline_decl = client.request('textDocument/hover', {'textDocument': {'uri': source.as_uri()}, 'position': {'line': 0, 'character': 4}})
        assert hline_decl and 'line' in hline_decl['contents']['value'] and 'string' in hline_decl['contents']['value'], hline_decl
        hline_use = client.request('textDocument/hover', {'textDocument': {'uri': source.as_uri()}, 'position': {'line': 0, 'character': 20}})
        assert hline_use and 'line' in hline_use['contents']['value'] and 'string' in hline_use['contents']['value'], hline_use

        # Hover on return-annotated bare typed function
        hg = client.request('textDocument/hover', {'textDocument': {'uri': source.as_uri()}, 'position': {'line': 1, 'character': 0}})
        assert hg and 'string' in hg['contents']['value'] and 'int64' in hg['contents']['value'], hg

        # Hover on inline bare typed lambda parameter
        hn = client.request('textDocument/hover', {'textDocument': {'uri': source.as_uri()}, 'position': {'line': 6, 'character': 18}})
        assert hn and 'n' in hn['contents']['value'] and 'int64' in hn['contents']['value'], hn
    finally:
        client.close()
