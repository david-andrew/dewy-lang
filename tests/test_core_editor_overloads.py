"""The editor shows every form of a function family: hover, signature help and completion."""
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''size = 3
let a = zeros(size)
let g:array<int64 length=[size size]> = zeros<int64>(size size)
# the area of a square or a rectangle
area2 = ((w:int64):>int64 => w*w)
    # a rectangle's, w wide and h high
    & ((w:int64 h:int64):>int64 => w*h)
let b = area2(2 3)
let c = area2(4)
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


def at(path, text, needle, offset=0):
    return {'textDocument': {'uri': path.as_uri()}, 'position': position(text, needle, offset)}


def hover(client, path, needle, offset=0):
    return client.request('textDocument/hover', at(path, SOURCE, needle, offset))['contents']['value']


def signature(client, path, text, needle, offset, version):
    client.set_text(path.as_uri(), text, version)
    return client.request('textDocument/signatureHelp', at(path, text, needle, offset))


def test_hover_shows_the_form_used_then_the_others(session):
    client, path = session
    text = hover(client, path, 'zeros(size)', 1)
    assert text.startswith('```dewy\nzeros=(n:int64):>array<float64>\n```'), text
    assert 'Form 1 of 4' in text, text
    assert 'zeros=<T>(...dims:array<int64<(>=? 0)>>):>array<T length=[…]>' in text, text
    assert 'at any rank' in text, text
    # (a generic form after type arguments: named, its refinements as written)
    text = hover(client, path, 'zeros<int64>', 1)
    assert text.startswith('```dewy\nzeros=(...dims:array<int64<(>=? 0)>>):>array<int64 length=[…]>\n```'), text
    # (only it takes a type argument and any number of dimensions)
    assert 'Form 4 of 4, the only one that fits this call.' in text and 'zeros=(n:int64):>array<float64>' not in text, text
    assert '<refinement>' not in text, text
    # (a program's own family: each form with its own description)
    text = hover(client, path, 'area2(2', 1)
    assert text.startswith('```dewy\narea2=(w:int64 h:int64):>int64\n```'), text
    # (two arguments: only the rectangle's form takes them)
    assert "a rectangle's, w wide and h high" in text and 'Form 2 of 2, the only one that fits this call.' in text, text
    assert 'area2=(w:int64):>int64' not in text, text
    text = hover(client, path, 'area2(4', 1)
    assert text.startswith('```dewy\narea2=(w:int64):>int64\n```'), text
    assert 'the area of a square' in text and 'Form 1 of 2, the only one that fits this call.' in text, text
    # (the name where it is declared: every form, each with its own description)
    text = hover(client, path, 'area2 = ((', 1)
    assert "# a rectangle's, w wide and h high\narea2=(w:int64 h:int64)" in text, text


def test_signature_help_offers_every_form(session):
    client, path = session
    result = signature(client, path, SOURCE, 'zeros(size)', len('zeros('), 2)
    labels = [s['label'] for s in result['signatures']]
    assert len(labels) == 4 and result['activeSignature'] == 0, result
    assert labels[1] == 'zeros=(...dims:array<int64<(>=? 0)>>):>array<float64 length=[…]>', labels
    params = result['signatures'][1]['parameters']
    assert [labels[1][a:b] for a, b in (p['label'] for p in params)] == ['...dims:array<int64<(>=? 0)>>']
    # (after type arguments: the generic forms only, from the one the call resolves to, as it is used)
    result = signature(client, path, SOURCE, 'zeros<int64>(size size)', len('zeros<int64>(size '), 3)
    assert result is not None and len(result['signatures']) == 2, result
    assert result['activeSignature'] == 1, result
    assert result['signatures'][1]['label'] == 'zeros=(...dims:array<int64<(>=? 0)>>):>array<int64 length=[…]>', result
    assert all('<refinement>' not in s['label'] for s in result['signatures']), result
    # (while typing: the first form whose parameters reach the argument being typed)
    typing = SOURCE.replace('let a = zeros(size)', 'let a = zeros(size ')
    result = signature(client, path, typing, 'zeros(size ', len('zeros(size '), 4)
    assert result['activeSignature'] == 1, result
    typing = SOURCE.replace('let a = zeros(size)', 'let a = zeros<int64>(')
    result = signature(client, path, typing, 'zeros<int64>(', len('zeros<int64>('), 5)
    assert [s['label'].startswith('zeros=(n:int64):>array<int64>') or '...dims' in s['label'] for s in result['signatures']] == [True, True], result
    # (a program's own family)
    result = signature(client, path, SOURCE, 'area2(2 3)', len('area2(2 '), 6)
    assert [s['label'] for s in result['signatures']] == ['area2=(w:int64):>int64', 'area2=(w:int64 h:int64):>int64']
    assert result['activeSignature'] == 1 and result['activeParameter'] == 1, result
    assert "a rectangle's" in result['signatures'][1]['documentation']['value'], result
    result = signature(client, path, SOURCE, 'area2(4)', len('area2('), 7)
    assert result['activeSignature'] == 0, result
    assert 'the area of a square' in result['signatures'][0]['documentation']['value'], result


def test_completion_says_how_many_forms(session):
    client, path = session
    text = SOURCE + 'let d = are\nlet e = zer\n'
    client.set_text(path.as_uri(), text, 2)
    for needle, name, count in (('= are', 'area2', 2), ('= zer', 'zeros', 4)):
        result = client.request('textDocument/completion', at(path, text, needle, len(needle)))
        items = {item['label']: item for item in result['items']}
        assert f'({count} forms)' in items[name]['detail'], items[name]
        assert 'Other forms' in items[name]['documentation']['value'], items[name]
