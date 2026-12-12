"""A dewy_reader loop condition diagnostic shows the same repair in hover."""

from pathlib import Path

from tests.test_core_editor_features import Client, compiler_path, position


def test_fallible_loop_condition_hover(tmp_path):
    fixtures = Path(__file__).parent / 'cases' / 'reader_fallible_guard'
    source = (fixtures / 'unparenthesized.dewy').read_text()
    repaired = (fixtures / 'parenthesized.dewy').read_text()
    path = tmp_path / 'fallible_guard.dewy'
    path.write_text(source)
    uri = path.as_uri()
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(uri, source, 1)
        message = 'parenthesize a fallible loop condition'
        diagnostic = next((item for item in diagnostics if message in item['message']), None)
        assert diagnostic is not None, diagnostics
        start = diagnostic['range']['start']
        assert start == position(source, 'or_throw', 0), diagnostic
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': uri},
            'position': start,
        })
        assert hover and message in hover['contents']['value'], hover
        diagnostics = client.set_text(uri, repaired, 2)
        assert not [item for item in diagnostics if item['severity'] == 1], diagnostics
    finally:
        client.close()
