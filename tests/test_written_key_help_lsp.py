"""A key the checked tree cannot show, `uint64.max`, is named as written.

The help reaches the editor: diagnostics and hover. Covers compiler/witness_ops.dewy
(wit_key); the other key shapes are in tests/test_guard_repairs_compile.py.
"""
import pytest

from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

KEY = '''main = () => {
    let counts:dict<uint64 string> = []
    if args().length >? 3 counts[uint64.max] = "top"
    printl(counts[uint64.max])
}
'''
KEY_HELP = 'guard this operation with `if uint64.max in? counts`'


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_written_key_in_diagnostic_and_hover(client, tmp_path):
    path = tmp_path / 'key.dewy'
    # (the checks that lower the program publish when the editor is quiet)
    found = messages(client, tmp_path, KEY, name=path.name, later=True)
    assert any(KEY_HELP in m for m in found), found
    res = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(KEY, 'counts[uint64.max])', 0),
    })
    assert res is not None
    assert KEY_HELP in res['contents']['value'], res
