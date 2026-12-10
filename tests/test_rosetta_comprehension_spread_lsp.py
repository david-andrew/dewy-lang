"""The comprehension spread error and its replacement in dewy_reader.dewy."""

from pathlib import Path

from tests.test_core_editor_features import Client, compiler_path


def test_comprehension_spread_help_in_diagnostic_and_hover(tmp_path):
    case = Path(__file__).parent / 'cases' / 'rosetta_comprehension_spread' / 'flatten.dewy'
    source = case.read_text()
    message = case.with_suffix('.err').read_text().strip()
    path = tmp_path / case.name
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(path.as_uri(), source, 1)
        matches = [diagnostic for diagnostic in diagnostics if message in diagnostic['message']]
        assert matches, diagnostics
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': matches[0]['range']['start'],
        })
        assert hover is not None and message in hover['contents']['value'], (matches, hover)
    finally:
        client.close()
