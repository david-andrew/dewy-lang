"""A swap's check names both indices.

Both reach the editor: diagnostics and hover. Covers compiler/facts_arrays.dewy
(fact_swap_other_need) and compiler/witness_ops.dewy (wit_index_report).
"""
import pytest

from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

SWAP = '''main = () => {
    let values:array<int64> = [1 2 3]
    let left_index = args().length - 1
    let right_index = args().length * 2
    values.swap(left_index right_index)
    printl(values)
}
'''
SWAP_HELP = 'check the index first (`if 0 <=? left_index <? values.length and values.length >? right_index'


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


@pytest.mark.parametrize('name,source,help,at', [
    ('swap', SWAP, SWAP_HELP, 'values.swap'),
])
def test_help_in_diagnostic_and_hover(client, tmp_path, name, source, help, at):
    path = tmp_path / f'{name}.dewy'
    # (the checks that lower the program publish when the editor is quiet)
    found = messages(client, tmp_path, source, name=path.name, later=True)
    assert any(help in m for m in found), found
    res = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(source, at, 0),
    })
    assert res is not None
    assert help in res['contents']['value'], res
