"""Growing-arena index invariant proves r05 cleanly and rejects OOB stores in LSP."""
# Covers compiler/facts_maps.dewy.
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_arena_index_invariant_lsp_diagnostics(client, tmp_path):
    ok_source = (
        'Dir:type = [files:int children:dict<string int>]\n'
        'main = () => {\n'
        '    nodes = [Dir[0 []]]\n'
        '    stack:array<int> = [0]\n'
        '    for_names = ["a" "b"]\n'
        '    loop nm in for_names {\n'
        '        cur = stack[stack.length - 1]\n'
        '        if nm not in? nodes[cur].children {\n'
        '            idx = nodes.length\n'
        '            nodes.push(Dir[1 []])\n'
        '            nodes[cur].children[nm] = idx\n'
        '        }\n'
        '        stack.push(nodes[cur].children[nm])\n'
        '    }\n'
        '    printl(nodes.length)\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found

    bad_source = (
        'Dir:type = [files:int children:dict<string int>]\n'
        'main = () => {\n'
        '    nodes = [Dir[0 []]]\n'
        '    stack:array<int> = [0]\n'
        '    for_names = ["a" "b"]\n'
        '    loop nm in for_names {\n'
        '        cur = stack[stack.length - 1]\n'
        '        if nm not in? nodes[cur].children {\n'
        '            nodes.push(Dir[1 []])\n'
        '            nodes[cur].children[nm] = nodes.length\n'
        '        }\n'
        '        stack.push(nodes[cur].children[nm])\n'
        '    }\n'
        '    printl(nodes.length)\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_source, name='bad.dewy', later=True)
    text = '\n'.join(found)
    assert 'cannot prove index is in bounds: `nodes[cur]`' in text, found
