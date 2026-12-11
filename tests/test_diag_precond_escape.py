"""Check that facts_preconds and witness_ops report escaped calls in the editor."""

import pytest

from tests.support import ROOT
from tests.test_core_editor_features import Client, compiler_path, hover_text


@pytest.mark.parametrize('case', ['value', 'named_length', 'library'])
def test_precondition_escape_hover(tmp_path, case):
    original = ROOT / 'tests/cases/diag_precond_escape' / f'{case}.dewy'
    assert_case_hover(tmp_path, original, 'index is in bounds')


def assert_case_hover(tmp_path, original, headline):
    path = tmp_path / original.name
    source = original.read_text()
    path.write_text(source)
    expected = original.with_suffix('.err').read_text().splitlines()
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(path.as_uri(), source, 1)
        if not any(d['severity'] == 1 for d in diagnostics):
            while True:
                publication = client.receive()
                if publication.get('method') == 'textDocument/publishDiagnostics':
                    diagnostics = publication['params']['diagnostics']
                    break
        errors = [d for d in diagnostics if headline in d['message']]
        assert errors, diagnostics
        hovered = hover_text(client, {
            'textDocument': {'uri': path.as_uri()},
            'position': errors[0]['range']['start'],
        })
        assert hovered and all(part in hovered for part in expected), hovered
        return errors[0]['message']
    finally:
        client.close()
