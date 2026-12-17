"""dewy_reader.dewy points to the attempted name in an unread binding."""
import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


@pytest.mark.parametrize('declaration', ['let match = 2', 'let match:int = 2', 'const match = 2'])
def test_keyword_binding(client, tmp_path, declaration):
    text = f'main = () => {{\n    {declaration}\n    printl(5)\n}}\n'
    path, diags = publish(client, tmp_path, 'score.dewy', text)
    [error] = assert_same_as_cli(path, diags, 'error', '`match` is a keyword')
    assert error['range']['start'] == {'line': 1, 'character': 4 + declaration.index('match')}
    assert 'Rename it to `match_`' in hover_at(client, path, error)
