"""A note naming a library contract shows the library's path under lib/, in the diagnostic's hover too."""
# Covers compiler/error_display.dewy.
from tests.test_core_editor_features import Client, compiler_path


def test_hover_names_the_library_contract(tmp_path):
    source = 'main = ():>void => {\n    let c:char = "ab"\n    printl(c)\n}\n'
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), source, 1)
        for _ in range(8):
            if any(d['severity'] == 1 for d in diags):
                break
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                diags = message['params']['diagnostics']
        error = next(d for d in diags if d['severity'] == 1)
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': error['range']['start'],
        })
        assert hover is not None, 'missing hover'
        text = hover['contents']['value']
        assert 'the contract is declared here' in text and '__dewycache__' not in text, text
    finally:
        client.close()
