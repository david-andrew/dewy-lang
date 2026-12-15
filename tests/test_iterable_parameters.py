"""The editor keeps iterable_parameters' public contract across specialization.

checker_type_names, checks_type_hooks and checker_call_convert recognize the type.
argument_order, checker_call_resolve and checker_instances specialize direct calls. checker_vardecls,
checker_idents, checker_expr, checks_thin, checker_lambda_body, checker_places and
intrinsic_expressions track borrowed uses. function_value_checks keeps the declared
type on a handle. ide_index, ide_decls and lsp_text must show the same signature.
"""
from pathlib import Path

import pytest

from tests.test_core_editor_features import Client, compiler_path, position
from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, hover_at, publish

CASES = Path(__file__).parent / 'cases' / 'iterable'


@pytest.fixture
def editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_iterable_parameters_hover(editor, tmp_path):
    source = (CASES / 'sources.dewy').read_text()
    path, diagnostics = publish(editor, tmp_path, 'sources.dewy', source)
    assert not diagnostics
    for word, expected in [('xs:', 'xs:iterable<int>'), ('xs {', 'xs: iterable<int>'),
                           ('total(a)', 'total=(xs:iterable<int>):>int'), ('iterable', 'iterable<T>')]:
        result = editor.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()}, 'position': position(source, word)})
        assert expected in result['contents']['value']


@pytest.mark.parametrize('name', ['wrong', 'escape', 'capture'])
def test_iterable_parameters_diagnostic(editor, tmp_path, name):
    path, diagnostics = publish(editor, tmp_path, name + '.dewy', (CASES / (name + '.dewy')).read_text())
    words = (CASES / (name + '.err')).read_text().strip()
    error, = assert_same_as_cli(path, diagnostics, 'error', words)
    assert words in hover_at(editor, path, error)
