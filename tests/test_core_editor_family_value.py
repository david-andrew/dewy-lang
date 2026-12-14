"""Hover on a function family used as a value shows its forms even when the use does not check
(ide_ops, checks_ident_hooks, function_value_checks, checks_cast_hooks)."""
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''# the area of a square or a rectangle
area2 = ((w:int):>int => w*w)
    # a rectangle's, w wide and h high
    & ((w:int h:int):>int => w*h)
let f1 = area2
let f2 = @area2
let f3 = zeros
let f4 = @zeros
let f5:<(int):>int> = @area2
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        client.set_text(path.as_uri(), SOURCE, 1)
        yield client, path
    finally:
        client.close()


def hover(client, path, needle, offset=0):
    pos = position(SOURCE, needle, offset)
    res = client.request('textDocument/hover', {'textDocument': {'uri': path.as_uri()}, 'position': pos})
    assert res is not None, f'no hover at {needle!r}'
    return res['contents']['value']


def test_hover_on_family_used_as_value_shows_all_forms(session):
    client, path = session
    for needle in ('f1 = area2', 'f2 = @area2'):
        text = hover(client, path, needle, len(needle) - 2)
        assert 'area2=(w:int):>int' in text, (needle, text)
        assert 'the area of a square' in text, (needle, text)
        assert "a rectangle's, w wide and h high" in text, (needle, text)
        assert 'area2=(w:int h:int):>int' in text, (needle, text)
        assert 'Form 1 of 2; the others:' in text, (needle, text)

    for needle in ('f3 = zeros', 'f4 = @zeros'):
        text = hover(client, path, needle, len(needle) - 2)
        assert 'zeros=(n:int64):>array<float64>' in text, (needle, text)
        assert 'Form 1 of 4; the others:' in text, (needle, text)
        assert 'zeros=<T>(...dims:array<int64<(>=? 0)>>):>array<T length=[…]>' in text, (needle, text)

    text = hover(client, path, 'f5:<(int):>int> = @area2', len('f5:<(int):>int> = @ar'))
    assert 'area2=(w:int):>int' in text, text
    assert 'area2=(w:int h:int):>int' in text, text


def test_hover_on_family_value_inside_function(tmp_path):
    source = (
        '# the area of a square or a rectangle\n'
        'area2 = ((w:int):>int => w*w)\n'
        "    # a rectangle's, w wide and h high\n"
        '    & ((w:int h:int):>int => w*h)\n'
        'main = () => {\n'
        '    let f = area2\n'
        '    let g = zeros<int64>\n'
        '}\n'
    )
    path = tmp_path / 'in_fn.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        client.set_text(path.as_uri(), source, 1)
        pos = position(source, 'let f = area2', len('let f = ar'))
        res = client.request('textDocument/hover', {'textDocument': {'uri': path.as_uri()}, 'position': pos})
        assert res is not None, 'no hover inside function'
        text = res['contents']['value']
        assert 'area2=(w:int):>int' in text and 'area2=(w:int h:int):>int' in text, text
    finally:
        client.close()
