"""What the editor shows reads as the program is written: refinements in errors, help and completion."""
import pytest

from tests.test_core_editor_features import Client, at, compiler_path

SOURCE = '''Small:type = int64<v => 0 <=? v and v <? 100>
Box:type=[count:int64<(>? 0)>=1 label:string=""]
scale=(x:Small y:int64<(>=? 0)>):>int64 => x*y
let box=Box[]
let total=scale(1 "two")
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        yield client, path
    finally:
        client.close()


def errors(client, path, text, version):
    return [d['message'] for d in client.set_text(path.as_uri(), text, version) if d['severity'] == 1]


def test_errors_print_refinements_as_written(session):
    client, path = session
    found = errors(client, path, SOURCE, 1)
    assert any("argument 'y' expects int64<(>=? 0)>, found string" in m for m in found), found
    # (a parameter keeps its written type: an alias by name, a contract as written)
    assert any('scale(x:Small y:int64<(>=? 0)>)' in m for m in found), found
    assert not any('<refinement>' in m for m in found), found


def test_a_field_contract_before_its_default(session):
    client, path = session
    text = SOURCE.replace('let total=scale(1 "two")', 'let total=box.')
    client.set_text(path.as_uri(), text, 1)
    result = client.request('textDocument/completion', at(path, text, 'box.', len('box.')))
    items = {item['label']: item for item in result['items']}
    assert items['count']['detail'] == 'int64<(>? 0)>', items['count']
    assert items['label']['detail'] == 'string', items['label']


def test_a_mismatch_names_the_written_contract(session):
    client, path = session
    text = SOURCE.replace('let total=scale(1 "two")', 'let wrong:string=Box[].count\nlet c:int64<(<? 0)>=box.count')
    found = errors(client, path, text, 1)
    assert found, found
    assert not any('<refinement>' in m for m in found), found


FAMILY = '''let names=["b" "a"]
let seen=set["x" "y"]
let a=names.sorted()
let b=seen.sorted()
'''


def test_a_family_declared_across_modules(tmp_path):
    # (`sorted` for arrays and for sets, declared in two library modules: one family of four
    # forms, in the order overload resolution collects them)
    path = tmp_path / 'main.dewy'
    path.write_text(FAMILY)
    client = Client(compiler_path(), tmp_path)
    try:
        assert not [d for d in client.set_text(path.as_uri(), FAMILY, 1) if d['severity'] == 1]
        text = client.request('textDocument/hover', at(path, FAMILY, 'names.sorted()', len('names.') + 1))['contents']['value']
        assert text.startswith('```dewy\nsorted=(xs:array<string> reverse:bool=false):>array<string>\n```'), text
        assert 'Form 1 of 4' in text and 'sorted=<T>(s:set<T> reverse:bool=false):>array<T>' in text, text
        text = client.request('textDocument/hover', at(path, FAMILY, 'seen.sorted()', len('seen.') + 1))['contents']['value']
        assert text.startswith('```dewy\nsorted=(s:set<string> reverse:bool=false):>array<string>\n```'), text
        assert 'Form 3 of 4' in text and 'sorted=<T>(xs:array<T> reverse:bool=false):>array<T>' in text, text
        result = client.request('textDocument/signatureHelp', at(path, FAMILY, 'seen.sorted()', len('seen.sorted(')))
        labels = [s['label'] for s in result['signatures']]
        assert len(labels) == 4 and result['activeSignature'] == 2, result
        assert labels[0] == 'sorted=<T>(xs:array<T> reverse:bool=false):>array<T>', labels
        assert labels[2] == 'sorted=(s:set<string> reverse:bool=false):>array<string>', labels
        text = FAMILY + 'let c=names.sorte\n'
        client.set_text(path.as_uri(), text, 2)
        result = client.request('textDocument/completion', at(path, text, 'names.sorte', len('names.sorte')))
        items = [i for i in result['items'] if i['label'] == 'sorted']
        assert len(items) == 1 and '(2 forms)' in items[0]['detail'], items
        assert 'sorted=<T>(xs:array<T> reverse:bool=false)' in items[0]['documentation']['value'], items
        text = FAMILY + 'let c=seen.sorte\n'
        client.set_text(path.as_uri(), text, 3)
        result = client.request('textDocument/completion', at(path, text, 'seen.sorte', len('seen.sorte')))
        items = [i for i in result['items'] if i['label'] == 'sorted']
        assert len(items) == 1 and '(2 forms)' in items[0]['detail'], items
        assert 'sorted=<T>(s:set<T> reverse:bool=false)' in items[0]['documentation']['value'], items
    finally:
        client.close()
