"""Dictionary shape diagnostics from checker_resolve and witness_ops reach the store."""

from tests.support import ROOT
from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.test_mut_widen_lsp import proof_diagnostics


def test_dictionary_value_shape_at_store(tmp_path):
    source = (ROOT / 'tests/cases/dictionary_value_shape/wrong_shape.dewy').read_text()
    path = tmp_path / 'wrong_shape.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        expected = 'expected shape [2 3], found [2 2]'
        diags = proof_diagnostics(client, path.as_uri(), source)
        assert any(d['range']['start']['line'] == 4 and expected in d['message']
                   for d in diags), diags
        hovered = hover_text(client, at(path, source, '] = a', 4))
        assert hovered and expected in hovered, hovered
    finally:
        client.close()
