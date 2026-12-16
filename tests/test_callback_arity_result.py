"""checks_program.dewy preserves inference for helpers with the wrong callback arity."""
from pathlib import Path

import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, cli, client, hover_at, publish


@pytest.mark.parametrize('name', ['draw', 'update'])
def test_callback_arity_result(client, tmp_path, name):
    file = Path(__file__).parent / 'cases/callback_arity_result' / f'{name}.dewy'
    path, diags = publish(client, tmp_path, file.name, file.read_text())
    [error] = assert_same_as_cli(path, diags, 'error', f'the game calls {name}')
    assert [d for d in diags if d['severity'] == 1] == [error]
    assert len([d for d in cli(path) if d[0] == 'error']) == 1
    assert f'`{name}_board`' in hover_at(client, path, error)
