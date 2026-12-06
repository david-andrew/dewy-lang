"""Allocation-count refinement diagnostics name the operand expression in LSP."""
# Covers compiler/witness_ops.dewy and compiler/nd_contract_ops.dewy.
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


def test_alloc_count_operand_name_reaches_editor(client, tmp_path):
    source = (
        'main = () => {\n'
        '    bad_h = if args().length >? 0 {3} else {-5}\n'
        '    g = zeros<0|1>(bad_h + 2 3)\n'
        '    printl(g.length[0])\n'
        '}\n'
    )
    found = messages(client, tmp_path, source, later=True)
    text = '\n'.join(found)
    assert 'cannot prove refinement `bad_h + 2 >=? 0`' in text, found
    assert 'the value' not in text, found
    assert 'help: check it first (`if bad_h + 2 >=? 0' in text, found
