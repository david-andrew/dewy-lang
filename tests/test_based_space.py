"""dewy_reader.dewy points at a separator in a based string."""
from pathlib import Path

import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


@pytest.mark.parametrize('name', ['hex', 'base64'])
def test_based_space(client, tmp_path, name):
    source = Path(__file__).parent / 'cases/based_space' / f'{name}.dewy'
    text = source.read_text()
    path, diags = publish(client, tmp_path, source.name, text)
    [d] = assert_same_as_cli(path, diags, 'error', 'based-string digit')
    assert d['range']['start']['character'] == text.index(' ')
    assert source.with_suffix('.err').read_text().strip() in hover_at(client, path, d)
