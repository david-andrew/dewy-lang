"""refine_siblings.dewy uses the receiver spelling available inside a method."""
from pathlib import Path

import pytest

from tests.test_lsp_deadlock_channel_diagnostics import client, hover_at, publish

CASES = Path(__file__).parent / 'cases' / 'tied_method_help'


@pytest.mark.parametrize('name, hint', [
    ('lone', 'ys.truncate(...)'),
    ('broken', "this record's tied fields"),
])
def test_tied_method_help(client, tmp_path, name, hint):
    text = (CASES / f'{name}.dewy').read_text()
    path, diags = publish(client, tmp_path, 'pair.dewy', text)
    while not diags:
        message = client.receive()
        if message.get('method') == 'textDocument/publishDiagnostics':
            diags = message['params']['diagnostics']
            break
    [error] = [d for d in diags if d['severity'] == 1]
    for message in (error['message'], hover_at(client, path, error)):
        assert hint in message
        assert '$self' not in message and '`.ys' not in message and "change 's" not in message
