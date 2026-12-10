"""The stability check in refine_rare, checker_captures and storage_place_checks names the write."""

from tests.support import ROOT
from tests.test_core_editor_features import Client, at, compiler_path, hover_text


def test_contract_rejection_names_later_write(tmp_path):
    source = (ROOT / 'tests/cases/contract_after_write/direct.dewy').read_text()
    path = tmp_path / 'direct.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        expected = 'the binding must stay stable after the contract is made'
        diags = client.set_text(path.as_uri(), source, 1)
        assert any(d['range']['start']['line'] == 4 and expected in d['message']
                   for d in diags), diags
        hovered = hover_text(client, at(path, source, 'n = 6'))
        assert hovered and expected in hovered, hovered
    finally:
        client.close()
