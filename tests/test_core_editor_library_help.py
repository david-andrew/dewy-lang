"""Hover, signature help and completion for library functions and methods: defaults, descriptions."""
from tests.test_core_editor_features import Client, compiler_path, position
import pytest

SOURCE = '''# Count up from the start.
# start: the first number
# step: how far each number is from the last
count_up=(start:int64 step:int64=1 label:string="n"):>int64=>start+step

let main = () => {
    let counts: dict<int int> = []
    let ks = counts.keys.sorted(reverse=true)
    let q = [3 1 2].sorted(key=(x)=>x reverse=true)
    let p = "a b".split(" ")
    let c = count_up(1 step=2)
}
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


def params(path, text, needle, offset=0, nth=0):
    return {'textDocument': {'uri': path.as_uri()}, 'position': position(text, needle, offset, nth)}


def hover(client, path, needle, offset=0, nth=0):
    result = client.request('textDocument/hover', params(path, SOURCE, needle, offset, nth))
    return result['contents']['value']


def signature(client, path, needle, offset):
    return client.request('textDocument/signatureHelp', params(path, SOURCE, needle, offset))


def test_hover_shows_defaults_and_parameter_descriptions(session):
    client, path = session
    text = hover(client, path, 'sorted', 2, 1)
    assert 'sorted=(xs:array<int> key:(int:>int) reverse:bool=false):>array<int>' in text, text
    assert '- `key`: a function giving what to sort by' in text, text
    assert '- `reverse`: true puts the largest first' in text, text
    text = hover(client, path, 'count_up', 2, 1)
    assert 'count_up=(start:int64 step:int64=1 label:string="n"):>int64' in text, text
    assert 'Count up from the start.' in text and '- `step`: how far each number is from the last' in text, text
    # Library names show as Dewy spells them.
    assert hover(client, path, 'keys', 1).startswith('```dewy\nkeys=('), hover(client, path, 'keys', 1)
    assert 'sep:string' in hover(client, path, 'split', 2)


def test_signature_help_for_method_calls_with_named_parameters(session):
    client, path = session
    result = signature(client, path, 'reverse=true)\n    let q', len('reverse='))
    signature_ = result['signatures'][result['activeSignature']]
    assert signature_['label'] == 'sorted=(s:set<int> reverse:bool=false):>array<int>'
    assert result['activeParameter'] == 1
    assert signature_['parameters'][1]['documentation'] == 'true puts the largest first'
    result = signature(client, path, 'x reverse=true', len('x reverse='))
    signature_ = result['signatures'][result['activeSignature']]
    labels = [signature_['label'][a:b] for a, b in (p['label'] for p in signature_['parameters'])]
    assert labels == ['xs:array<int>', 'key:(int:>int)', 'reverse:bool=false'], labels
    assert result['activeParameter'] == 2
    assert 'what to sort by' in signature_['parameters'][1]['documentation']
    result = signature(client, path, 'step=2', len('step='))
    assert result['activeParameter'] == 1
    assert result['signatures'][result['activeSignature']]['parameters'][1]['documentation'] == 'how far each number is from the last'
    result = signature(client, path, 'split(" ")', len('split('))
    assert result['activeParameter'] == 0 or result['activeParameter'] == 1


def test_completion_items_carry_signature_and_description(session):
    client, path = session
    text = SOURCE.replace('counts.keys.sorted(reverse=true)', 'counts.keys.sor')
    client.set_text(path.as_uri(), text, 2)
    result = client.request('textDocument/completion', params(path, text, 'counts.keys.sor', len('counts.keys.sor')))
    items = {item['label']: item for item in result['items']}
    item = items['sorted']
    assert 'reverse:bool=false' in item['detail'], item
    documentation = item['documentation']['value']
    assert 'the members in order' in documentation and '- `reverse`: true puts the largest first' in documentation
    assert 'key:(' in documentation, documentation  # the other form, with key=
