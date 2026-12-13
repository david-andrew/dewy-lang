"""A dynamic function value keeps its result proof diagnostic in LSP hover."""
from tests.support import case_source
from tests.test_core_editor_diagnostic_help import client
from tests.test_mut_widen_lsp import proof_diagnostics


def test_reassigned_function_value_hover(client, tmp_path):
    path = tmp_path / 'main.dewy'
    source = case_source('falserej2_function_value/reassigned')
    path.write_text(source)
    diagnostics = proof_diagnostics(client, path.as_uri(), source)
    message = 'cannot prove refinement'
    failure = next(d for d in diagnostics if message in d['message'])
    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()}, 'position': failure['range']['start'],
    })
    assert hover and message in hover['contents']['value']
