"""habits.dewy distinguishes UTF-8 bytes from Unicode code points."""
from tests.support import case_source
from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


def test_ord_hint(client, tmp_path):
    path, diags = publish(client, tmp_path, 'letter.dewy', case_source('ord_hint/non_ascii'))
    [error] = assert_same_as_cli(path, diags, 'error', "unknown function 'ord'")
    for message in (error['message'], hover_at(client, path, error)):
        assert 'Only a single ASCII byte gives the code point' in message
        assert 'bytes.length =? 1' in message
        assert 'chr(n)' not in message
