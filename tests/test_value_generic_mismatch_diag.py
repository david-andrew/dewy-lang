"""Value-generics mismatch message names the body-chosen value in CLI and LSP (nd_contract_ops)."""
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages

MISMATCH = '''tile = <side:int>():>array<int length=[side side]> => {
    side = 3
    return zeros<int>(4 4)
}
printl(tile().length)
'''

UNKNOWN = '''tile = <side:int>(k:int):>array<int length=[side side]> => {
    side = 3
    if k >? 0 { return zeros<int>(k k) }
    return zeros<int>(3 3)
}
printl(tile(4).length)
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_value_generic_body_mismatch_in_lsp(client, tmp_path):
    found = messages(client, tmp_path, MISMATCH, later=True)
    text = '\n'.join(found)
    assert "'side' is chosen by the body as 3, but the return has size 4" in text, found
    assert 'matches its declared extent' not in text, found


def test_value_generic_body_unknown_return_size_in_lsp(client, tmp_path):
    found = messages(client, tmp_path, UNKNOWN, later=True)
    text = '\n'.join(found)
    assert "'side' is chosen by the body as 3, but cannot prove the return has size 3" in text, found
