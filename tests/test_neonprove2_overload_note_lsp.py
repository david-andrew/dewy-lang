"""Refinement contract notes point to the called overload and reach LSP diagnostics."""
# Covers compiler/witness_ops.dewy.
import subprocess
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest
from tests.waiting import patience


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_zeros_overload_contract_note_cli_and_lsp(client, tmp_path):
    source = (
        'main = () => {\n'
        '    a = zeros(2 2)\n'
        '    h:int64 = if args().length >? 0 {3} else {-1}\n'
        '    g = zeros<0|1>(h 3)\n'
        '    printl(a.length[0] + g.length[0])\n'
        '}\n'
    )
    path = tmp_path / 'zeros_note.dewy'
    path.write_text(source)
    checked = subprocess.run([compiler_path(), 'check', path], text=True, capture_output=True, timeout=patience(60))
    assert checked.returncode != 0
    out = checked.stdout + checked.stderr
    assert 'cannot prove refinement `h >=? 0`' in out, out
    # (the library's place as a note shows it, under lib/: not by the path of the build's copy)
    assert 'lib/prelude/nd.dewy:12:' in out and 'note: the contract is declared here' in out, out
    assert '__dewycache__' not in out and 'lib/prelude/nd.dewy:10:' not in out, out

    found = messages(client, tmp_path, source, name='zeros_note_lsp.dewy', later=True)
    text = '\n'.join(found)
    assert 'cannot prove refinement `h >=? 0`' in text, found
    assert 'note: the contract is declared here' in text, found
