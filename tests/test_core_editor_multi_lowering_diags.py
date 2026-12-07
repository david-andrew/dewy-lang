"""Idle lowering in the language server reports unproven obligations across every function."""
# Covers compiler/diagnostic_exit.dewy, compiler/error_display.dewy,
# compiler/facts_lifecycle.dewy, compiler/lsp_requests.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages

SOURCE = '''split_nl = (buf:string):>[string string] | none => {
    let nl = buf.find("\\n")
    if nl is? Missing return none
    [buf[..nl) buf[nl + 1..]]
}
split_colon = (line:string):>[string string] | none => {
    let c = line.find(":")
    if c is? Missing return none
    [line[..c) line[c + 1..]]
}
main = () => {
    printl(split_nl("a\\nb"))
    printl(split_colon("k:v"))
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_lowering_reports_obligations_in_multiple_functions(client, tmp_path):
    found = messages(client, tmp_path, SOURCE, 'multi_lower.dewy', later=True)
    assert len(found) == 2, found
    assert any('buf[nl + 1..]' in m and 'help: check the bounds first' in m for m in found), found
    assert any('line[c + 1..]' in m and 'help: check the bounds first' in m for m in found), found
