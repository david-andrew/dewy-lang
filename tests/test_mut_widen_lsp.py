"""`@x` for a refined mutable parameter: the check it owes shows in diagnostics and hover."""
# Covers compiler/mut_widen.dewy, compiler/checker_call_convert.dewy, compiler/checker_call_resolve.dewy
# and compiler/witness_ops.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''next_byte = (data:array<uint8> @pos:int64<(>=? 0)>):>uint8 | none => {
    if pos >=? data.length return none
    pos += 1
    data[pos - 1]
}

main = (args:array<string>) => {
    let data:array<uint8> = [1 2 3]
    let pos:int64 = args.length - 2
    printl(next_byte(data @pos))
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def proof_diagnostics(client, uri, source):
    """The diagnostics once the proof checks have run: they come in a later publish."""
    diags = client.set_text(uri, source, 1)
    while not [d for d in diags if d['severity'] == 1]:
        msg = client.receive()
        if msg.get('method') == 'textDocument/publishDiagnostics':
            diags = msg['params']['diagnostics']
    return diags


def test_entry_obligation_names_the_check_and_the_declaration(client, tmp_path):
    path = tmp_path / 'widen.dewy'
    path.write_text(SOURCE)
    diags = proof_diagnostics(client, path.as_uri(), SOURCE)
    hit = [d for d in diags if 'cannot prove refinement `pos >=? 0`' in d['message']]
    assert hit, diags
    message = hit[0]['message']
    assert 'check it first (`if pos >=? 0' in message, message
    assert 'declare `pos` as `int64<(>=? 0)>` where it is made' in message, message
    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(SOURCE, 'pos)', 0),
    })
    assert hover is not None
    assert 'declare `pos` as' in hover['contents']['value'], hover


def test_proven_entry_has_no_diagnostic(client, tmp_path):
    source = SOURCE.replace('args.length - 2', 'args.length').replace('let pos:int64 =', 'let pos:int64 =')
    path = tmp_path / 'widen_ok.dewy'
    path.write_text(source.replace('let pos:int64 = args.length', 'let pos:int64 = 0'))
    diags = client.set_text(path.as_uri(), path.read_text(), 1)
    assert not [d for d in diags if d['severity'] == 1], diags
