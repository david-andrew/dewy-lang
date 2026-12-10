"""Check settled recursive results and errors in the editor."""
import pytest

from tests.support import ROOT
from tests.test_core_editor_diagnostic_help import client  # noqa: F401
from tests.test_core_editor_features import at, hover_text


CASES = ROOT / 'tests/cases/recursive_local_results'


def test_recursive_result_hover(client, tmp_path):
    """The checker_lambda_body and checks_ident_hooks expose the recursive result shape."""
    path = tmp_path / 'shape_pattern.dewy'
    source = (CASES / path.name).read_text()
    path.write_text(source)
    diagnostics = client.set_text(path.as_uri(), source, 1)
    assert not [item for item in diagnostics if item['severity'] == 1], diagnostics
    assert 'error & [code:int]' in hover_text(client, at(path, source, 'e.code'))


@pytest.mark.parametrize(('name', 'message'), [
    ('generic_missing_result.dewy', 'a recursive generic closure needs an explicit return type'),
    ('growing_payload.dewy', 'the recursive error result keeps growing'),
])
def test_recursive_result_diagnostic(client, tmp_path, name, message):
    """The poly_ops and decimal_ops checks report a result they cannot settle."""
    path = tmp_path / name
    source = (CASES / path.name).read_text()
    path.write_text(source)
    diagnostics = client.set_text(path.as_uri(), source, 1)
    assert any(message in item['message'] for item in diagnostics), diagnostics
