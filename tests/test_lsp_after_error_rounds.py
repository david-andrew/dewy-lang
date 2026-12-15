"""After an error in a body, the editor checks again without that body, as `dewy check` does for
the next error: proofs are decided in those runs too (compiler/lsp_drive.dewy sets errors_only for
a lowering check with bodies left out; compiler/driver_compile.dewy returns to it), and a function
that is never called is still reported (compiler/checks_program.dewy; only a blanked item's text
hides calls, ide_blanked)."""
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_lsp_deadlock_channel_diagnostics import cli

SOURCE = '''add = (x:int64 y:int64):>int64 => x + y
mk = (@n:int64) => {
    n.foo()
    @add
}
main = () => {
    let v:int64 = 1
    let f = mk(@v)
    printl(f(1 2))
    printl(mk(@v)(3 4))
}
later = () => {
    let w:int64 = "text"
}
'''

# (two proofs in separate functions: the second is found once the first's body is left out)
PROOFS = '''shrink = (@xs:array<int> word:string):>void => { if word.is_digit xs.pop(); }
f = (@xs:array<int>):>int => {
    if xs.is_empty return 0
    shrink(@xs "1")
    xs[0]
}
main = () => { let xs = [1]; printl(f(@xs)) }
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def lowered(client, path, text):
    """The diagnostics published once the editor has lowered the program in a quiet moment."""
    client.set_text(path.as_uri(), text, 1)
    while True:
        message = client.receive()
        if message.get('method') == 'textDocument/publishDiagnostics':
            return message['params']['diagnostics']


def shown(diags):
    return sorted((d['severity'], d['range']['start']['line'], d['range']['start']['character'],
                   d['message'].split('\n')[0]) for d in diags)


def from_cli(path):
    return sorted(({'error': 1, 'warning': 2}[k], line, ch, msg) for k, line, ch, msg in cli(path) if k != 'note')


@pytest.mark.parametrize('name,text', [('cascade.dewy', SOURCE), ('proofs.dewy', PROOFS)])
def test_every_error_and_warning_of_dewy_check(client, tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    want = from_cli(path)
    assert sum(1 for d in want if d[0] == 1) >= 2, want
    assert shown(lowered(client, path, text)) == want
