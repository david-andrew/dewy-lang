"""`read_bytes` gives no FileExists: matching it is refused, in the diagnostic and in its LSP hover."""
# Covers lib/std/files.jo and lib/std/errors.jo.
from tests.test_core_editor_features import Client, compiler_path

SOURCE = '''main = ():>void => {
    match p"{cwd}/never-created.bin".read_bytes {
        <FileExists> => printl("exists")
        _ => printl("other")
    }
}
'''


def test_hover_refuses_file_exists_for_read_bytes(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        for _ in range(8):
            if any(d['severity'] == 1 for d in diags):
                break
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                diags = message['params']['diagnostics']
        error = next(d for d in diags if d['severity'] == 1)
        wanted = 'type pattern FileExists is not a member of'
        assert wanted in error['message'], error
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': error['range']['start'],
        })
        assert hover is not None, 'missing hover'
        assert wanted in hover['contents']['value'], hover
    finally:
        client.close()
