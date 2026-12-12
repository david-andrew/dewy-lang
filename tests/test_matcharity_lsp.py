"""Hover shows unpack_branches, dewy_reader and checker_type_names diagnostics at their source."""
from pathlib import Path

import pytest

from tests.test_core_editor_features import Client, compiler_path, position

CASES = Path(__file__).parent / 'cases' / 'matcharity'


@pytest.mark.parametrize('case', ['wrong_if', 'wrong_match', 'typed_arity', 'sequence_arity',
                                  'keyword_loop', 'keyword_match', 'keyword_if', 'keyword_import',
                                  'error_value', 'local_error_value'])
def test_matcharity_hover(tmp_path, case):
    source = (CASES / f'{case}.dewy').read_text()
    message = (CASES / f'{case}.err').read_text().strip()
    path = tmp_path / f'{case}.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        uri = path.as_uri()
        diagnostics = client.set_text(uri, source, 1)
        diag = next((d for d in diagnostics if message in d['message']), None)
        assert diag, diagnostics
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': uri},
            'position': diag['range']['start'],
        })
        assert hover and message in hover['contents']['value'], hover
        if case.startswith('keyword_'):
            word = case.removeprefix('keyword_')
            assert diag['range']['start'] == position(source, word + ':', 0)
            repaired = source.replace(word, word + '_')
            assert not [d for d in client.set_text(uri, repaired, 2) if d['severity'] == 1]
    finally:
        client.close()
