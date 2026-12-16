"""dewy_reader.dewy distinguishes a brace interpolation from an extra map item."""
import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


@pytest.mark.parametrize('item, expected', [
    ('"{" -> "}"', "r'{' -> r'}'"),
    ("'{'->'}'", "r'{' -> r'}'"),
    ('"{"text"}"', 'remove the extra'),
    ('"oops"', 'remove the extra'),
])
def test_dict_brace_hint(client, tmp_path, item, expected):
    text = 'let pairs = ["(" -> ")" ' + item + ']\nprintl(pairs)\n'
    path, diags = publish(client, tmp_path, 'braces.dewy', text)
    [d] = assert_same_as_cli(path, diags, 'error', expected)
    assert expected in hover_at(client, path, d)
