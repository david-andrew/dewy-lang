"""coerce_expression.dewy should name each generic exception missing from storage."""
from pathlib import Path

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


def test_generic_exception_hint(client, tmp_path):
    source = Path(__file__).parent / 'cases/generic_exception_hint/missing.dewy'
    path, diagnostics = publish(client, tmp_path, source.name, source.read_text())
    [error] = assert_same_as_cli(path, diagnostics, 'error', 'to keep generic exceptions')
    assert 'Closed<int> | Closed<bool>' in hover_at(client, path, error)
