"""A failed optional payload check reaches the editor at the argument."""
from tests.support import case_source
from tests.test_core_editor_diagnostic_help import client
from tests.test_mut_widen_lsp import proof_diagnostics


def test_optional_parameter_diagnostic_hover(client, tmp_path):
    path = tmp_path / 'main.dewy'
    source = case_source('falserej2_optional_parameter/wrong_literal')
    path.write_text(source)
    diagnostics = proof_diagnostics(client, path.as_uri(), source)
    message = 'refinement refuted'
    failure = next(d for d in diagnostics if message in d['message'])
    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()}, 'position': failure['range']['start'],
    })
    assert hover and message in hover['contents']['value']
