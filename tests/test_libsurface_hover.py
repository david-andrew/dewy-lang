"""The library-surface diagnostics reach the editor's hover: a record parameter's
refinement the caller did not check (compiler/refine_rare.dewy ref_record_entry_contracts),
a handle to a function with such a contract (compiler/function_value_checks.dewy), and a
bare function argument's help with the call written out (compiler/checks_thin_expr.dewy)."""
import pytest

from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, at, compiler_path, hover_text

STACK = '''Stack:type = [items:array<int>
  length = ():>int64 => items.length ]
peek = (s:Stack<s.length >? 0>):>int => s.items[0]
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_unchecked_record_refinement_hovers(client, tmp_path):
    source = STACK + 'use = (s:Stack):>int => peek(s)\nmain = () => printl(use(Stack[[1]]))\n'
    found = messages(client, tmp_path, source, later=True)
    assert any('cannot prove refinement `s.length >? 0` for `peek(s)`' in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', source, 'peek(s)', 5))
    assert 'cannot prove refinement `s.length >? 0`' in hovered, hovered


def test_handle_to_a_record_contract_hovers(client, tmp_path):
    source = (STACK.replace('peek = (s:', 'peek = (@s:')
              + 'main = () => {\n    let f = @peek\n    printl("x")\n}\n')
    found = messages(client, tmp_path, source)
    assert any("'peek' cannot be a function value" in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', source, '@peek', 1))
    assert "'peek' cannot be a function value: its callers prove the contract on `@s`" in hovered, hovered


def test_bare_function_argument_help_hovers(client, tmp_path):
    source = ('d = (x:int64):>int64 => x + 1\n'
              'apply = (f:((x:int64):>int64)):>int64 => f(1)\n'
              'main = () => printl(apply(d))\n')
    found = messages(client, tmp_path, source)
    assert any('as `apply(@d)`' in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', source, 'apply(d)', 6))
    assert "write `@d` for the function itself, as `apply(@d)`" in hovered, hovered
