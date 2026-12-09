"""A cell shared with closures may hold functions unless a closure sharing it can be stored in it.

Covers compiler/cell_cycles.dewy (the flow check) and compiler/lower_storage.dewy (check_cell_type,
which asks it only for a cell whose type can hold functions)."""
import pytest

from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, at, compiler_path, hover_text


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


OK_SOURCE = (
    'keep_all = <T>(xs:array<T>):>array<T> => {\n'
    '    let out:array<T> = []\n'
    '    add = ($capture @out x:T):>void => out.push(x)\n'
    '    loop x in xs add(x)\n'
    '    return out\n'
    '}\n'
    'inc = (x:int):>int => x + 1\n'
    'main = () => {\n'
    '    fs = keep_all([@inc])\n'
    '    printl"{fs.length}"\n'
    '}\n'
)

# (the editor lowers what top-level code reaches)
CYCLE_SOURCE = (
    'Step:type=(n:int64):>void\n'
    'steps = () => {\n'
    '    let out:array<Step> = []\n'
    "    go = ($capture @out n:int64):>void => printl'{n} {out.length}'\n"
    '    out.push(@go)\n'
    '}\n'
    'steps()\n'
)


def test_function_values_from_outside_are_accepted(client, tmp_path):
    found = messages(client, tmp_path, OK_SOURCE, name='ok.dewy', later=False)
    assert not found, found


def test_cycle_points_at_the_store_and_shows_in_hover(client, tmp_path):
    path = tmp_path / 'cycle.dewy'
    path.write_text(CYCLE_SOURCE)
    diags = client.set_text(path.as_uri(), CYCLE_SOURCE, 1)
    # (lowering's checks publish again once the editor is quiet)
    while not diags:
        message = client.receive()
        if message.get('method') == 'textDocument/publishDiagnostics':
            diags = message['params']['diagnostics']
    errors = [d for d in diags if d.get('severity', 1) == 1]
    assert len(errors) == 1, diags
    message = errors[0]['message']
    assert "this can store a closure that shares 'out'" in message, errors
    assert 'keep it alive forever' in message, errors
    assert errors[0]['range']['start']['line'] == 4, errors
    hovered = hover_text(client, at(path, CYCLE_SOURCE, 'out.push(@go)', 0))
    assert "this can store a closure that shares 'out'" in hovered, hovered
