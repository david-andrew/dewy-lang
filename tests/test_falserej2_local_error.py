"""Check the local union published by checker_vardecls and one_off_errors."""
from tests.support import case_source
from tests.test_core_editor_diagnostic_help import client
from tests.test_core_editor_features import at, hover_text


def test_annotated_match_local_in_hover(client, tmp_path):
    path = tmp_path / 'main.dewy'
    source = case_source('falserej2_local_error/match')
    path.write_text(source)
    diagnostics = client.set_text(path.as_uri(), source, 1)
    assert not [d for d in diagnostics if d['severity'] == 1]
    hover = hover_text(client, at(path, source, '    r\n', 4))
    assert '(variable) r: int64 | error' in hover


def test_unrelated_error_family_diagnostic_in_hover(client, tmp_path):
    path = tmp_path / 'main.dewy'
    source = case_source('falserej2_local_error/other_family')
    path.write_text(source)
    diagnostics = client.set_text(path.as_uri(), source, 1)
    failure = next(d for d in diagnostics if 'type mismatch' in d['message'])
    hover = hover_text(client, {
        'textDocument': {'uri': path.as_uri()}, 'position': failure['range']['start'],
    })
    assert 'type mismatch' in hover and 'ReadError' in hover
