"""iterable_parameters.dewy and checks_call_errors.dewy explain stored integer elements."""
from pathlib import Path

import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


@pytest.mark.parametrize("name", ["bits", "indirect"])
def test_iterable_int_hint(client, tmp_path, name):
    file = Path(__file__).parent / f'cases/iterable_int_hint/{name}.dewy'
    path, diags = publish(client, tmp_path, file.name, file.read_text())
    [d] = assert_same_as_cli(path, diags, 'error', 'iterable<int>')
    hover = hover_at(client, path, d)
    assert 'int64' in hover and '[loop x in bits int(x)]' in hover


def test_iterable_int_hint_non_integer(client, tmp_path):
    file = Path(__file__).parent / 'cases/iterable/wrong.dewy'
    path, diags = publish(client, tmp_path, file.name, file.read_text())
    [d] = assert_same_as_cli(path, diags, 'error', 'iterable<int>')
    assert 'int(x)' not in hover_at(client, path, d)
