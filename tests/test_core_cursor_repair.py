"""witness_ops suggests protecting a unit decrement at its source."""
import subprocess

from tests.test_core_editor_features import Client, compiler_path
from tests.waiting import patience


def check_repair(tmp_path, source, advice, fixed):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    compiler = compiler_path()
    bad = subprocess.run([compiler, 'check', path], text=True, capture_output=True, timeout=patience(30))
    assert bad.returncode != 0 and advice in bad.stderr + bad.stdout, bad
    client = Client(compiler, tmp_path)
    try:
        diagnostics = client.set_text(path.as_uri(), source, 1)
        if not diagnostics:
            while True:
                message = client.receive()
                if message.get('method') == 'textDocument/publishDiagnostics':
                    diagnostics = message['params']['diagnostics']
                    break
        issue = next(d for d in diagnostics if advice in d['message'])
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()}, 'position': issue['range']['start'],
        })
        assert advice in hover['contents']['value'], hover
    finally:
        client.close()
    path.write_text(fixed)
    subprocess.run([compiler, 'check', path], check=True, timeout=patience(30))


def test_decrement_repair(tmp_path):
    source = '''rewind = (a:array<string> floor:int) => {
    let x:int = a.length
    loop x >? floor {
        x -= 1
        printl(a[x])
    }
}
rewind([] -1)
'''
    check_repair(tmp_path, source, 'inside `if x >? 0`', source.replace(
        'x -= 1\n        printl(a[x])', 'if x >? 0 { x -= 1; printl(a[x]) } else break'))
