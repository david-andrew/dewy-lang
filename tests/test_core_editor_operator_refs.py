"""References and definition on operator-overload methods include operator syntax sites."""
# Covers compiler/ide_decls.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''Vec:type = [
    x:int64
    y:int64
    __add__ = (o:Vec):>Vec => Vec[x + o.x y + o.y]
]

Ring:type = [
    data:array<int64>
    __index__ = (i:int64):>int64 => data[i % data.length]
    __setindex__ = (i:int64 v:int64):>void => { data[i % data.length] = v }
]

main = ():>void => {
    let a = Vec[1 2]
    let b = Vec[3 4]
    let c = a + b
    let d = c + a
    let r = Ring[[10 20 30]]
    r[0] = 99
    let v0 = r[0]
    let v1 = r[1]
    printl("{d.x} {v0} {v1}")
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
    return {
        'textDocument': {'uri': path.as_uri()},
        'position': position(SOURCE, needle, offset),
    }


def test_operator_overload_references_and_definition(session):
    client, path = session

    # References on __add__ include the declaration and both `+` call sites
    add_refs = client.request('textDocument/references', {
        **at(path, '__add__'),
        'context': {'includeDeclaration': True},
    })
    add_lines = {r['range']['start']['line'] for r in add_refs}
    assert add_lines == {3, 15, 16}, add_refs

    # References on __index__ include the declaration and both `r[...]` read sites
    idx_refs = client.request('textDocument/references', {
        **at(path, '__index__'),
        'context': {'includeDeclaration': True},
    })
    idx_lines = {r['range']['start']['line'] for r in idx_refs}
    assert idx_lines == {8, 19, 20}, idx_refs

    # References on __setindex__ include the declaration and `r[0] = 99`
    set_refs = client.request('textDocument/references', {
        **at(path, '__setindex__'),
        'context': {'includeDeclaration': True},
    })
    set_lines = {r['range']['start']['line'] for r in set_refs}
    assert set_lines == {9, 18}, set_refs

    # Definition and hover on `+` and `[` jump to / describe the overload
    add_def = client.request('textDocument/definition', at(path, 'a + b', 2))
    assert add_def is not None and add_def['range']['start']['line'] == 3, add_def

    add_hover = client.request('textDocument/hover', at(path, 'a + b', 2))
    assert add_hover is not None and '__add__' in add_hover['contents']['value'], add_hover

    idx_def = client.request('textDocument/definition', at(path, 'r[0]\n', 1))
    assert idx_def is not None and idx_def['range']['start']['line'] == 8, idx_def
