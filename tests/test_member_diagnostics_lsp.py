"""Member and checked-conversion diagnostics in witness_ops and checks_cast_hooks."""
from pathlib import Path

import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_permfix_diag_notes_lsp import _idle_diagnostics
from tests.test_lsp_related_notes import related_of


@pytest.mark.parametrize('case,expected', [
    ('counted_member/short', '3 <? bank.accounts.length'),
    ('member_diagnostics/spans', 'h.open =? true'),
    ('member_diagnostics/convert', 'r.to_int64 ?? fallback'),
])
def test_member_diagnostics_in_hover(tmp_path, case, expected):
    source = (Path(__file__).parent / 'cases' / (case + '.dewy')).read_text()
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        error, = _idle_diagnostics(client, path, source)
        if case == 'member_diagnostics/spans':
            assert (3, 13, 'the contract is declared here') in related_of(error)
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': error['range']['start'],
        })
        for message in (error['message'], hover['contents']['value']):
            assert expected in message
            assert '$self' not in message
    finally:
        client.close()
