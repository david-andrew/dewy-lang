"""Typing symbols for names: `\\Delta` completes to `Δ`, a rename's new name may spell one that
way, and the editor's picker reads the same table from the server."""
import json
from pathlib import Path

import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''let main = () => {
    dr = 1
    printl(dr)
    s = "a\\n"
}
'''

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        client.set_text(path.as_uri(), SOURCE, 1)
        yield client, path
    finally:
        client.close()


def test_backslash_completes_a_symbol(session):
    client, path = session
    assert '\\' in client.capabilities['completionProvider']['triggerCharacters']
    text = SOURCE.replace('    dr = 1\n', '    dr = 1\n    x = \\De\n')
    client.set_text(path.as_uri(), text, 2)
    result = client.request('textDocument/completion', {'textDocument': {'uri': path.as_uri()}, 'position': position(text, '\\De', 3)})
    items = {item['label']: item for item in result['items']}
    delta = items['\\Delta']
    assert delta['textEdit']['newText'] == 'Δ' and delta['filterText'] == '\\Delta', delta
    assert delta['textEdit']['range'] == {'start': position(text, '\\De'), 'end': position(text, '\\De', 3)}, delta
    assert delta['labelDetails']['description'] == 'Δ'
    assert '\\delta' in items and '\\alpha' not in items, list(items)
    # (the exact case first)
    assert min(items.values(), key=lambda item: item['sortText'])['label'] == '\\Delta'
    # (not in a string, where a backslash escapes)
    result = client.request('textDocument/completion', {'textDocument': {'uri': path.as_uri()}, 'position': position(text, '\\n"', 2)})
    assert not any(item['label'].startswith('\\') for item in result['items']), result


def test_rename_spells_symbols_with_escapes(session):
    client, path = session
    result = client.request('textDocument/rename', {'textDocument': {'uri': path.as_uri()},
                                                    'position': position(SOURCE, 'dr = 1'), 'newName': '\\Delta r'})
    edits = result['changes'][path.as_uri()]
    assert [edit['newText'] for edit in edits] == ['Δr', 'Δr'], edits
    result = client.request('textDocument/rename', {'textDocument': {'uri': path.as_uri()},
                                                    'position': position(SOURCE, 'dr = 1'), 'newName': 'x\\_1'})
    assert {edit['newText'] for edit in result['changes'][path.as_uri()]} == {'x₁'}, result


def test_the_picker_reads_the_servers_table(session):
    client, _ = session
    table = client.request('dewy/symbols', {})
    by_name = {entry['name']: entry for entry in table}
    assert by_name['Delta']['symbol'] == 'Δ' and by_name['pi']['symbol'] == 'π', by_name
    assert by_name['_1']['symbol'] == '₁' and by_name['^2']['symbol'] == '²'
    assert all(entry['description'] for entry in table)
    package = json.loads((ROOT / 'editors/vscode/package.json').read_text())
    assert any(c['command'] == 'dewy.insertSymbol' for c in package['contributes']['commands'])
    assert any(k['command'] == 'dewy.insertSymbol' for k in package['contributes']['keybindings'])
    assert 'core-symbols.js' in package['files']
    script = (ROOT / 'editors/vscode/core-symbols.js').read_text()
    assert "ask('dewy/symbols'" in script and 'clipboard.writeText' in script
