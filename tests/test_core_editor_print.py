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
