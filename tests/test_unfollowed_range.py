"""A named range guard from witness_ops reaches the editor and checks as written."""

from tests.support import ROOT
from tests.test_core_editor_features import Client, compiler_path


def test_hover_names_both_bounds_of_the_saved_value(tmp_path):
    cases = ROOT / 'tests/cases/unfollowed_range'
    path = tmp_path / 'direct.dewy'
    source = (cases / path.name).read_text().replace('y', 'bits')
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(path.as_uri(), source, 1)
        while not any(d['severity'] == 1 for d in diagnostics):
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                diagnostics = message['params']['diagnostics']
        diagnostic = next(d for d in diagnostics if d['severity'] == 1)
        guard = 'if bits >=? 0 and bits <=? 9'
        assert guard in diagnostic['message']
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()}, 'position': diagnostic['range']['start'],
        })
        assert guard in hover['contents']['value']
    finally:
        client.close()
