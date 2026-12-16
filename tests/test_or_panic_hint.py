"""checks_thin.dewy gives a usable fallback for an attempted or_panic operator."""
import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


@pytest.mark.parametrize('tail, expected', [
    (' or_panic', '?? panic("...")'),
    (' or_panic  # parse', '?? panic("...")'),
    ('\n    9', 'discard this value'),
])
def test_or_panic_hint(client, tmp_path, tail, expected):
    text = 'value = (s:string):>int => {\n    int(s)' + tail + '\n}\nprintl(value("1"))\n'
    path, diags = publish(client, tmp_path, 'operand.dewy', text)
    [d] = assert_same_as_cli(path, diags, 'error', expected)
    assert expected in hover_at(client, path, d)
