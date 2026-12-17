"""checks_call_errors.dewy explains a mutation through an unhandled result."""
from pathlib import Path

import pytest

from tests.test_lsp_deadlock_channel_diagnostics import client, hover_at, publish

CASES = Path(__file__).parent / 'cases' / 'forwarded_receiver'


@pytest.mark.parametrize('name', ['optional', 'fallible'])
def test_forwarded_receiver(client, tmp_path, name):
    text = (CASES / f'{name}.dewy').read_text()
    path, diags = publish(client, tmp_path, 'counter.dewy', text)
    while not diags:
        message = client.receive()
        if message.get('method') == 'textDocument/publishDiagnostics':
            diags = message['params']['diagnostics']
            break
    [error] = [d for d in diags if d['severity'] == 1]
    assert text.splitlines()[error['range']['start']['line']].strip() == 'c.bump()'
    for message in (error['message'], hover_at(client, path, error)):
        assert 'this method changes its Counter receiver' in message
        assert 'let value = result ?? return' in message
        assert '$receiver' not in message and 'needs `@`' not in message
