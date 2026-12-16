"""checks_call_errors.dewy shows the array contract at a rejected mutable call."""
from pathlib import Path

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


def test_place_array_hint(client, tmp_path):
    source = Path(__file__).parent / 'cases/place_array_hint/missing.dewy'
    path, diagnostics = publish(client, tmp_path, source.name, source.read_text())
    [error] = assert_same_as_cli(path, diagnostics, 'error', 'mutable refinement access')
    assert 'let copy:Block = ...' in hover_at(client, path, error)
