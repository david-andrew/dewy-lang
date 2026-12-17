"""Format-sweep diagnostic checks in the LSP server."""
# Covers compiler/witness_nodes.dewy, compiler/witness_ops.dewy, compiler/checks_cast_hooks.dewy, compiler/habit_warnings.dewy.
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


def test_bitwise_and_fallback_narrowing_diagnostics_in_lsp(client, tmp_path):
    bitwise_src = (
        'pack = (cp:uint32):>uint8 => (0xF0 | (cp >> 18)) as uint8\n'
        'main = () => printl(pack(1))\n'
    )
    found = messages(client, tmp_path, bitwise_src, later=True)
    text = '\n'.join(found)
    assert 'cannot prove `240 | (cp >> 18)` fits in uint8' in text, found
    assert 'if (240 | (cp >> 18)) <=? uint8.max' in text, found

    fallback_src = (
        'pick = (flag:bool a:int64 b:int64):>uint8 => (if flag a else b) as uint8\n'
        'main = () => printl(pick(true 1 2))\n'
    )
    found2 = messages(client, tmp_path, fallback_src, later=True)
    text2 = '\n'.join(found2)
    assert 'cannot prove the value fits in uint8' in text2, found2
    assert 'if the value' not in text2, found2
    assert '$runtime_assert the value' not in text2, found2


def test_transmute_help_does_not_suggest_same_type(client, tmp_path):
    src = (
        'f = (n:int64):>uint64 => (n >> 63) transmute uint64\n'
        'main = () => printl(f(-1))\n'
    )
    found = messages(client, tmp_path, src, later=True)
    text = '\n'.join(found)
    assert 'let w:int64 = ...`, then `w transmute uint64`' in text, found
    assert 'let w:uint64 = ...`, then `w transmute uint64`' not in text, found


def test_as_after_comparison_warns_in_lsp(client, tmp_path):
    src = (
        'check = (a:uint64 b:int64):>uint64 => a >? b as uint64\n'
        'main = () => printl(check(5 3))\n'
    )
    found = messages(client, tmp_path, src, later=True)
    text = '\n'.join(found)
    assert '`as` binds looser than `>?`' in text, found
    assert 'write `a >? (b as uint64)`' in text, found
