"""Hovering a resolved identifier or literal with an error includes diagnostic text and help."""
# Covers compiler/lsp_text.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''add = (a:int64 b:int64):>int64 => a + b

bad_lit = ():>int64 => {
    let x:int64 = "oops"
    x
}

bad_call = ():>int64 => {
    let s = "two"
    add(1 s)
}

unchecked_get = (xs:array<int64> i:int64):>int64 => xs[i]

main = ():>void => {
    printl("{bad_lit()} {bad_call()} {unchecked_get([1 2] 0)}")
}
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        assert any(d['severity'] == 1 for d in diags), diags
        yield client, path, diags
    finally:
        client.close()


def hover_at(client, path, needle, offset=0):
    res = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(SOURCE, needle, offset),
    })
    assert res is not None, f'missing hover at {needle!r}+{offset}'
    return res['contents']['value']


def test_hover_includes_error_diagnostic_and_help(session):
    client, path, diags = session

    # Literal with type mismatch: hover shows type + Error
    lit_hover = hover_at(client, path, '"oops"', 2)
    assert 'string' in lit_hover and 'Error:' in lit_hover and 'type mismatch' in lit_hover, lit_hover

    # Resolved identifier passed with wrong type: hover shows variable type + Error
    arg_hover = hover_at(client, path, 'add(1 s)', 6)
    assert 's: string' in arg_hover and 'Error:' in arg_hover, arg_hover


def test_hover_includes_bounds_error_and_help(tmp_path):
    src = '''split_nl = (buf:string):>[string string] | none => {
    let nl = buf.find("\\n")
    if nl is? Missing return none
    [buf[..nl) buf[nl + 1..]]
}

main = ():>void => {
    printl(split_nl("a\\nb"))
}
'''
    path = tmp_path / 'bounds.dewy'
    path.write_text(src)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), src, 1)
        if not [d for d in diags if d['severity'] == 1]:
            while True:
                msg = client.receive()
                if msg.get('method') == 'textDocument/publishDiagnostics':
                    diags = msg['params']['diagnostics']
                    break
        bounds_diags = [d for d in diags if d['severity'] == 1]
        assert bounds_diags, diags
        bhover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': bounds_diags[0]['range']['start'],
        })
        assert bhover is not None, bounds_diags
        btext = bhover['contents']['value']
        assert 'buf: string' in btext and 'Error:' in btext, btext
        assert 'help: check the bounds first' in btext, btext
    finally:
        client.close()
