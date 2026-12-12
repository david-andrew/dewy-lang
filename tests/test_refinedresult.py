"""Dependent result diagnostics from refine_rare reach the editor at the return."""
from tests.support import case_source
from tests.test_core_editor_diagnostic_help import client
from tests.test_mut_widen_lsp import proof_diagnostics


def test_method_return_diagnostic(client, tmp_path):
    path = tmp_path / 'ledger.dewy'
    source = case_source('refinedresult/method_rejected')
    path.write_text(source)
    diagnostics = proof_diagnostics(client, path.as_uri(), source)
    message = 'cannot prove refinement `add(value) - 1 >=? 0`'
    matches = [d for d in diagnostics if message in d['message']]
    assert len(matches) == 1, diagnostics
    assert 'note: the contract is declared here' in matches[0]['message']
    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()}, 'position': matches[0]['range']['start'],
    })
    assert hover and message in hover['contents']['value'], hover
