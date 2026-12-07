"""Core Dewy builtins provide signatures and descriptions in hover and signature help."""
# Covers compiler/lsp_requests.dewy, compiler/lsp_text.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''main = ():>void => {
    let xs:array<int64> = fill(int64(0) 3)
    xs.push(42)
    xs.extend([int64(7)])
    let b = bytes("hi")
    let f = float64(xs[0])
    printl("len={xs.length} b={b.length} f={f}")
}
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        assert not [d for d in diags if d['severity'] == 1], diags
        yield client, path
    finally:
        client.close()


def at(path, needle, offset=0):
    return {'textDocument': {'uri': path.as_uri()}, 'position': position(SOURCE, needle, offset)}


def test_builtin_hover_and_signature_help(session):
    client, path = session
    # Hover on builtins shows signature + description, not bare `(builtin) name`.
    h_printl = client.request('textDocument/hover', at(path, 'printl(', 2))['contents']['value']
    assert 'printl=(...values:any' in h_printl and 'newline' in h_printl, h_printl

    h_push = client.request('textDocument/hover', at(path, 'xs.push(42)', len('xs.')))['contents']['value']
    assert 'array<T>.push=(value:T):>void' in h_push and 'Append' in h_push, h_push

    h_fill = client.request('textDocument/hover', at(path, 'fill(', 1))['contents']['value']
    assert 'fill=<T>(value:T count:int64):>array<T>' in h_fill, h_fill

    # Signature help works on builtins and numeric conversions with accurate activeParameter.
    s_push = client.request('textDocument/signatureHelp', at(path, 'xs.push(42)', len('xs.push(')))
    assert s_push and s_push['signatures'][0]['label'] == 'array<T>.push=(value:T):>void', s_push
    assert s_push['activeParameter'] == 0, s_push

    s_ext = client.request('textDocument/signatureHelp', at(path, 'xs.extend([int64(7)])', len('xs.extend(')))
    assert s_ext and s_ext['signatures'][0]['label'] == 'array<T>.extend=(items:array<T>):>void', s_ext
    assert s_ext['activeParameter'] == 0, s_ext

    s_printl = client.request('textDocument/signatureHelp', at(path, 'printl("len=', len('printl(')))
    assert s_printl and s_printl['signatures'][0]['label'].startswith('printl=(...values:any'), s_printl

    s_fill = client.request('textDocument/signatureHelp', at(path, 'fill(int64(0) 3)', len('fill(int64(0) ')))
    assert s_fill and s_fill['activeParameter'] == 1, s_fill

    s_f64 = client.request('textDocument/signatureHelp', at(path, 'float64(xs[0])', len('float64(')))
    assert s_f64 and s_f64['signatures'][0]['label'] == 'float64=(value:any):>float64', s_f64

    s_bytes = client.request('textDocument/signatureHelp', at(path, 'bytes("hi")', len('bytes(')))
    assert s_bytes and s_bytes['signatures'][0]['label'] == 'bytes=(text:string):>array<uint8>', s_bytes
