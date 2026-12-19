"""Every help, note and did-you-mean the compiler attaches to a diagnostic reaches the editor in its message."""
from tests.test_core_editor_features import Client, compiler_path
import pytest

MISSPELLED = '''main=()=>{
    let counter=0
    printl"{countr}"
}
'''

UNPROVEN = '''magnitude=(step:int64):>int64=>abs(step)
printl(magnitude(int64.min))
'''

OR_CONTINUE = '''main=()=>{
    loop i in [0..3) {
        let v = "5"
        let n = v or_continue
        printl"{n}"
    }
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def messages(client, tmp_path, text, name='main.dewy', later=False):
    """The messages published for a document: its first check's, and with later=True the next publish's."""
    path = tmp_path / name
    path.write_text(text)
    found = [d['message'] for d in client.set_text(path.as_uri(), text, 1)]
    if later:
        # (the checks that lower the program run when the editor is quiet, and publish again)
        while True:
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                found += [d['message'] for d in message['params']['diagnostics']]
                break
    return found


def test_did_you_mean_reaches_the_editor(client, tmp_path):
    found = messages(client, tmp_path, MISSPELLED)
    assert any("unknown name 'countr'" in m and "(did you mean 'counter'?)" in m for m in found), found


def test_help_and_notes_reach_the_editor_on_their_own_lines(client, tmp_path):
    found = messages(client, tmp_path, UNPROVEN, later=True)
    text = '\n'.join(found)
    assert 'cannot prove `abs(step)` fits in int64: it overflows when `step` is `int64.min`' in text, found
    lines = [line for message in found for line in message.split('\n')]
    assert 'help: check it first (`if step >? int64.min …`)' in lines, lines
    assert "help: or keep it an `int` (and the result of `magnitude` too), or convert with `int64<overflow='wrap'>(abs(step))` or `int64<overflow='saturate'>(abs(step))` to wrap or saturate it" in lines, lines
    assert 'help: or stop the program when it fails: `$runtime_assert step >? int64.min`' in lines, lines
    assert sum(line.startswith('help: ') for line in lines) >= 3, lines


def test_notes_with_a_headline_reach_the_editor(client, tmp_path):
    source = '''main=()=>{
    let xs=[1 2 3]
    let ys=[1 2]
    printl(xs .+ ys)
}
'''
    found = messages(client, tmp_path, source, later=True)
    lines = [line for message in found for line in message.split('\n')]
    assert 'note: `xs.length` is 3' in lines and 'note: `ys.length` is 2' in lines, found
    assert 'help: change the operand of length 2 to have 3 elements, or one element to broadcast' in lines, found


def test_or_continue_suggestion_reaches_the_editor(client, tmp_path):
    found = messages(client, tmp_path, OR_CONTINUE)
    assert any('?? continue' in m for m in found), found


def test_dictionary_guard_reaches_the_editor(client, tmp_path):
    source = '''read = (counts:dict<string int> name:string):>int => counts[name]
printl(read([] "oak"))
'''
    found = messages(client, tmp_path, source, later=True)
    lines = [line for message in found for line in message.split('\n')]
    assert 'help: guard this operation with `if name in? counts`' in lines, found
