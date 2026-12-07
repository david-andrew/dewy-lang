"""Explicit .copy on move-only generators and containers reports in LSP diagnostics."""
# Covers compiler/checks_thin_expr.dewy.
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_generator_explicit_copy_rejected_in_lsp(client, tmp_path):
    source = (
        'main = () => {\n'
        '    let gs:array<generator<int>> = [(lazy loop i in [0..3) { i })]\n'
        '    let gs2 = gs.copy\n'
        '    loop g in gs { printl([g...]) }\n'
        '    loop g in gs2 { printl([g...]) }\n'
        '}\n'
    )
    found = messages(client, tmp_path, source, name='gen_copy.dewy')
    text = '\n'.join(found)
    assert 'cannot copy a generator (array<generator<int>>)' in text, found
