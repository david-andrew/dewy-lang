"""binary_operator_checks.dewy keeps the quantity alternatives in an equality error."""
from pathlib import Path

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


def test_quantity_equality(client, tmp_path):
    source = Path(__file__).parent / 'cases/quantity_equality/different.dewy'
    path, diagnostics = publish(client, tmp_path, source.name, source.read_text())
    [error] = assert_same_as_cli(path, diagnostics, 'error', 'cannot compare')
    hover = hover_at(client, path, error)
    assert 'Length' in hover and 'Mass' in hover
