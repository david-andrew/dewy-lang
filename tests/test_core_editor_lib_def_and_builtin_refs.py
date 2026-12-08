"""Library definition avoids .jo internals and builtin references list call sites."""
# Covers compiler/lsp_handlers.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''import net

main = ():>void => {
    let _ = net.tcp_listen(0)
    let xs:array<int64> = []
    xs.push(1)
    xs.push(2)
    let d:dict<string int64> = dict<string int64>()
    let ks = d.keys()
    let s = "hello"
    let ok = s.startswith("he")
    printl("{ks.length}")
    printl("{ok}")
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


def test_library_definition_stays_in_dewy_and_builtin_refs_find_calls(session):
    client, path = session

    # Dewy stdlib function jumps to Dewy source
    net_def = client.request('textDocument/definition', at(path, 'tcp_listen'))
    assert net_def is not None and net_def['uri'].endswith('/net.dewy'), net_def

    # .jo implementation stdlib functions do not jump into .jo files
    assert client.request('textDocument/definition', at(path, 'startswith')) is None
    assert client.request('textDocument/definition', at(path, 'd.keys', 2)) is None

    # Builtin references return all user call sites
    printl_refs = client.request('textDocument/references', {
        **at(path, 'printl("{ks'),
        'context': {'includeDeclaration': True},
    })
    assert printl_refs and len(printl_refs) == 2, printl_refs
    assert {r['range']['start']['line'] for r in printl_refs} == {11, 12}

    push_refs = client.request('textDocument/references', {
        **at(path, 'xs.push(1)', 3),
        'context': {'includeDeclaration': False},
    })
    assert push_refs and len(push_refs) == 2, push_refs
    assert {r['range']['start']['line'] for r in push_refs} == {5, 6}

    # Document highlight on builtins also highlights all call sites
    printl_hl = client.request('textDocument/documentHighlight', at(path, 'printl("{ks'))
    assert printl_hl and len(printl_hl) == 2, printl_hl

    # Builtins still cannot be renamed
    client.serial += 1
    client.send('textDocument/prepareRename', at(path, 'printl("{ks'), client.serial)
    while True:
        resp = client.receive()
        if resp.get('id') == client.serial:
            assert 'error' in resp, resp
            break
