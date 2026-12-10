"""Wrongly applied integer ranges in checker_resolve.dewy and checks_type_hooks.dewy."""

from pathlib import Path

import pytest

from tests.test_core_editor_features import Client, compiler_path


@pytest.mark.parametrize('name,annotation,replacement', [
    ('wrapped', 'int64<(2..36)>', '2..36'),
    ('half_open', 'int64<(2..36]>', 'int64<n => 2 <? n <=? 36>'),
])
def test_wrapped_integer_range_diagnostic_and_hover(tmp_path, name, annotation, replacement):
    case = Path(__file__).parent / 'cases' / 'rosetta_scalar_range_diagnostic' / f'{name}.dewy'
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
        fixed = source.replace(annotation, replacement)
        assert not [diagnostic for diagnostic in client.set_text(path.as_uri(), fixed, 2)
                    if diagnostic['severity'] == 1]
    finally:
        client.close()
