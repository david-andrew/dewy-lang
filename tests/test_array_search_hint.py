"""checks_call_errors.dewy distinguishes array predicate and value searches."""
from pathlib import Path

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


def test_array_search_hint(client, tmp_path):
    source = Path(__file__).parent / 'cases/array_search_hint/value.dewy'
    path, diags = publish(client, tmp_path, source.name, source.read_text())
    [d] = assert_same_as_cli(path, diags, 'error', 'predicate')
    assert 'xs.index_of(value)' in hover_at(client, path, d)


def test_array_search_hint_user_function(client, tmp_path):
    source = '''find = (xs:array<int> name:string) => name
let cells:array<int> = [1 6 3]
printl(cells.find(6))
'''
    _, diags = publish(client, tmp_path, 'custom.dewy', source)
    assert any(d['severity'] == 1 for d in diags)
    assert all('index_of' not in d['message'] for d in diags)
