"""Shape and byte-size errors from type_format and overload_diagnostics reach hover."""

import pytest

from tests.support import ROOT
from tests.test_core_editor_features import Client, compiler_path, hover_text


@pytest.mark.parametrize('case', ['optional_shape', 'optional_borrow', 'byte_size'])
def test_shape_and_byte_diagnostics_in_hover(tmp_path, case):
    case_path = ROOT / 'tests/cases/shape_and_byte_diagnostics' / f'{case}.dewy'
    source = case_path.read_text()
    expected = case_path.with_suffix('.err').read_text().strip()
    path = tmp_path / case_path.name
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), source, 1)
        matched = [d for d in diags if expected in d['message']]
        assert matched, diags
        hovered = hover_text(client, {
            'textDocument': {'uri': path.as_uri()},
            'position': matched[0]['range']['start'],
        })
        assert hovered and expected in hovered, hovered
    finally:
        client.close()
