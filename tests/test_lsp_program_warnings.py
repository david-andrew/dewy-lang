"""Warnings about the whole program reach the editor as `dewy check` prints them, but not from a
check that leaves something out after an error (compiler/checks_program.dewy,
compiler/deadlock_graph.dewy and ide_partial, set by compiler/lsp_drive.dewy from
compiler/lsp_requests.dewy's skips)."""
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, cli, hover_at, publish


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


UNCALLED = '''widen = (x:int64):>int64 => x * 2
main = () => {
    printl"hi"
}
'''


def test_never_called_warning(client, tmp_path):
    path, diags = publish(client, tmp_path, 'uncalled.dewy', UNCALLED)
    [warn] = assert_same_as_cli(path, diags, 'warning', 'is never called')
    assert "'widen' is never called" in hover_at(client, path, warn)


# (a module: nothing runs)
UNINSTANTIATED = '''first = <T>(xs:array<T>):>T => xs[0]
'''


def test_uninstantiated_generic_warning(client, tmp_path):
    path, diags = publish(client, tmp_path, 'generic.dewy', UNINSTANTIATED)
    assert_same_as_cli(path, diags, 'warning', 'nothing in this file instantiates')


# (after the error in fill, the editor checks again without fill's body: its send is not seen)
PARTIAL = '''fill = (c:Channel<int64>):>void | Unsent<int64> | Canceled => {
    let x:int64 = "oops"
    c.send(x) or_throw
}
helper = () => 3
main = () => {
    let c = channel<int64>(1)
    concurrent {
        spawn fill(c)
        printl"{c.receive}"
    }
}
'''


def test_no_channel_deadlock_while_a_body_is_left_out(client, tmp_path):
    path, diags = publish(client, tmp_path, 'partial.dewy', PARTIAL)
    # (no channel deadlock: fill's send is only left out; helper is truly never called, and its
    # name is written nowhere else)
    want = sorted(d[3] for d in cli(path) if d[0] != 'note')
    assert want == ["'helper' is never called: nothing runs it (call it, as `helper()` where it should run)",
                    'type mismatch: expected int64, found string'], want
    assert sorted(d['message'] for d in diags) == want, diags


# (an error outside any function: the editor blanks that item out of the text and checks again,
# and the text no longer shows the call in it)
BLANKED = '''helper = () => 3
let x:int64 = "oops" + helper()
main = () => {
    printl"hi"
}
'''


def test_no_never_called_while_an_item_is_blanked_out(client, tmp_path):
    path, diags = publish(client, tmp_path, 'blanked.dewy', BLANKED)
    assert diags and not [d for d in diags if 'never called' in d['message']], diags


def test_main_result_check_is_not_yet_in_the_editor(client, tmp_path):
    """compiler/checks_main.dewy dewy_main_refused: `dewy check` refuses a main that gives back a
    number, and the editor does not yet (its own tests still write `main = () => 42`). Remove this
    test with that gate once they are fixed."""
    path, diags = publish(client, tmp_path, 'number_main.dewy', 'main = () => 42\n')
    assert any(d[0] == 'error' and 'main gives back no exit code' in d[3] for d in cli(path)), cli(path)
    assert not [d for d in diags if d['severity'] == 1], diags


def test_completion_in_main_knows_the_globals_it_reads(client, tmp_path):
    """compiler/lsp_drive.dewy: a completion's check is not checked from main first (it would stop
    at the completed name before the globals main reads have their types)."""
    text = ('Point:type=[x:float64 y:float64]\nlet world=Point[1.0 2.0]\nshow=()=>printl(world.y)\n'
            'main=()=>{\n    printl("{world.x}")\n    show()\n}\n')
    path, _ = publish(client, tmp_path, 'globals.dewy', text)
    response = client.request('textDocument/completion', {
        'textDocument': {'uri': path.as_uri()}, 'position': {'line': 4, 'character': 11}})
    items = {item['label']: item for item in response['items']}
    assert items['world'].get('detail') == 'Point', items.get('world')
