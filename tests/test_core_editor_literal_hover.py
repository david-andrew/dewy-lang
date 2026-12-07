"""Hovering literals shows their exact checked type without shadowing interpolations."""
# Covers compiler/ide_decls.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''main = ():>void => {
    let a = 42
    let b:uint8 = 7
    let c = 3.14
    let f:float64 = 2.5
    let d:float32 = 0.5
    let e = true
    let s = "hello {a}"
    let r = r"raw\\text"
    let ch = b'a'
    let buf = b"abc"
    let p = p"notes.txt"
    printl("{a} {b} {c} {f} {d} {e} {s} {r} {ch} {buf.length} {p}")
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


def test_literal_hover_types_and_interpolation_precedence(session):
    client, path = session
    assert hover_at(client, path, '42') == '```dewy\nint\n```'
    assert hover_at(client, path, '7\n') == '```dewy\nuint8\n```'
    assert hover_at(client, path, '3.14') == '```dewy\nrational\n```'
    assert hover_at(client, path, '2.5') == '```dewy\nfloat64\n```'
    assert hover_at(client, path, '0.5') == '```dewy\nfloat32\n```'
    assert hover_at(client, path, 'true') == '```dewy\nbool\n```'
    assert hover_at(client, path, '"hello {a}"', 2) == '```dewy\nstring\n```'
    # Hovering `a` inside the interpolation still shows the local `a`, not `string`.
    interp = hover_at(client, path, '{a}', 1)
    assert '(variable) a: int' in interp, interp
    assert hover_at(client, path, 'r"raw', 0) == '```dewy\nstring\n```'
    assert hover_at(client, path, "b'a'", 0) == '```dewy\nuint8\n```'
    assert hover_at(client, path, 'b"abc"', 0) == '```dewy\narray<uint8>\n```'
    assert hover_at(client, path, 'p"notes.txt"', 0) == '```dewy\nPath\n```'
