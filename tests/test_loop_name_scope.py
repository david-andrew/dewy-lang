"""Out-of-scope loop variables diagnosed while an empty global still needs its type.

Covers compiler/prelude_ops.dewy, compiler/checks_hints.dewy, compiler/ide_decls.dewy,
compiler/ide_index.dewy and compiler/lsp_requests.dewy.
"""
from pathlib import Path
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_features import Client, hover_text
from tests.waiting import patience


CASES = Path(__file__).parent / 'cases' / 'loop_name_scope'


@pytest.mark.parametrize('case', ['capture_after', 'unpack_before', 'capture_before',
                                  'closure_before', 'call_after'])
def test_loop_scope_on_command_line_and_hover(compiler, tmp_path, case):
    path = tmp_path / f'{case}.dewy'
    source = (CASES / path.name).read_text()
    path.write_text(source)
    expected = (CASES / f'{case}.err').read_text().strip()
    for args in (['check', path], ['--internal-proof-check', 'build', path, '-o', tmp_path / 'out']):
        result = subprocess.run([compiler, *args], capture_output=True, text=True, timeout=patience(30))
        assert result.returncode == 1, result.stderr
        assert result.stderr.count('error:') == 1 and expected in result.stderr, result.stderr

    client = Client(compiler, tmp_path)
    try:
        diags = client.set_text(path.as_uri(), source, 1)
        errors = [d for d in diags if d.get('severity', 1) == 1]
        assert len(errors) == 1 and expected in errors[0]['message'], diags
        start = errors[0]['range']['start']
        name = expected.split("'")[1]
        assert source.splitlines()[start['line']][start['character']:].startswith(name)
        hover = hover_text(client, {'textDocument': {'uri': path.as_uri()}, 'position': start})
        assert expected in hover, hover
    finally:
        client.close()


def test_unrelated_body_still_allows_more_errors(compiler, tmp_path):
    path = tmp_path / 'separate.dewy'
    path.write_text('spans = []\n'
                    'main = () => { spans.push(1) }\n'
                    'first = () => { printl(unknown_first) }\n'
                    'second = () => { printl(unknown_second) }\n')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    assert result.returncode == 1, result.stderr
    assert "unknown name 'unknown_first'" in result.stderr, result.stderr
    assert "unknown name 'unknown_second'" in result.stderr, result.stderr
