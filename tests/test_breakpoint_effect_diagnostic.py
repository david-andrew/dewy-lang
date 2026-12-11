"""The editor explains why a source breakpoint violates no_effects."""

from pathlib import Path

from tests.test_core_editor_features import Client, at, compiler_path, hover_text


def test_breakpoint_effect_in_hover(tmp_path):
    case = Path(__file__).parent / 'cases/debugging/breakpoint_no_effects.dewy'
    text = case.read_text()
    source = tmp_path / case.name
    source.write_text(text)
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(source.as_uri(), text, 1)
        errors = [diagnostic['message'] for diagnostic in diagnostics if diagnostic['severity'] == 1]
        assert len(errors) == 1, diagnostics
        message = '`$breakpoint` collects live values and pauses execution'
        assert message in errors[0]
        assert message in hover_text(client, at(source, text, '$breakpoint'))
    finally:
        client.close()
