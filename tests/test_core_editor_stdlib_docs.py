"""Hovering stdlib functions shows concise, accurate doc comments."""
# Covers compiler/ide_text.dewy, lib/core/str.jo, lib/core/math.jo, lib/core/array.jo,
# lib/math_int.jo, lib/std/nd.jo, lib/net.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''import net

main = ():>void => {
    let _ = net.tcp_listen(0)
    let xs:array<int64> = [3 1 4]
    xs.insert(2 1)
    let hi = max(10 20)
    let lo = min(10 20)
    let hi32 = max(int32(3) int32(5))
    let tot = sum(xs)
    let d:dict<string int64> = dict<string int64>()
    let ks = d.keys()
    let s = "hello world"
    let a = s.startswith("he")
    let b = s.endswith("ld")
    printl("{hi} {lo} {hi32} {tot} {ks.length} {a} {b}")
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


def hover_at(client, path, needle, offset=0):
    res = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(SOURCE, needle, offset),
    })
    assert res is not None, f'missing hover at {needle!r}+{offset}'
    return res['contents']['value']


def test_stdlib_function_hover_docs(session):
    client, path = session

    listen = hover_at(client, path, 'tcp_listen', 0)
    assert '\n---\n' in listen and 'loopback' in listen, listen

    ins = hover_at(client, path, 'xs.insert', 3)
    assert '\n---\n' in ins and 'value' in ins.lower(), ins

    hi = hover_at(client, path, 'max(10', 0)
    assert '\n---\n' in hi and 'larger' in hi.lower(), hi

    lo = hover_at(client, path, 'min(10', 0)
    assert '\n---\n' in lo and 'smaller' in lo.lower(), lo

    hi32 = hover_at(client, path, 'max(int32', 0)
    assert '\n---\n' in hi32 and 'larger' in hi32.lower(), hi32

    tot = hover_at(client, path, 'sum(xs)', 0)
    assert '\n---\n' in tot and 'total' in tot.lower(), tot

    ks = hover_at(client, path, 'd.keys', 2)
    assert '\n---\n' in ks and 'keys' in ks.lower(), ks

    sw = hover_at(client, path, 'startswith', 0)
    assert '\n---\n' in sw and 'prefix' in sw.lower(), sw

    ew = hover_at(client, path, 'endswith', 0)
    assert '\n---\n' in ew and 'suffix' in ew.lower(), ew
