"""habits.dewy suggests the two string padding methods in both interfaces."""
from pathlib import Path

import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


@pytest.mark.parametrize('side,method', [('left', 'pad_start'), ('right', 'pad_end')])
def test_padding_hint(client, tmp_path, side, method):
    source = Path(__file__).parent / 'cases/padding_hint' / f'{side}.dewy'
    path, diags = publish(client, tmp_path, source.name, source.read_text())
    [d] = assert_same_as_cli(path, diags, 'error', f'pad_{side}')
    assert f's.{method}(10)' in hover_at(client, path, d)
