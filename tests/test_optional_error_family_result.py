"""Keep optional results open to contextual errors in one_off_errors.dewy."""

from tests.support import ROOT
from tests.test_core_editor_diagnostic_help import client  # noqa: F401
from tests.test_core_editor_features import at, hover_text


def test_optional_error_family_in_editor(client, tmp_path):
    case = ROOT / 'tests/cases/one_off_errors/optional_family_result.dewy'
    path = tmp_path / case.name
    source = case.read_text()
    path.write_text(source)
    diagnostics = client.set_text(path.as_uri(), source, 1)
    assert not [entry for entry in diagnostics if entry['severity'] == 1], diagnostics
    hover = hover_text(client, at(path, source, 'relay(1)'))
    assert 'relay=(mode:int):>(int | exception)?' in hover, hover
