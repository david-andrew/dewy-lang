"""A failed proof blames a change only on what can change the value, in the editor too."""
# Covers compiler/witness_ops.dewy and compiler/facts_loops.dewy.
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


def test_an_element_store_is_not_blamed_for_a_length(client, tmp_path):
    source = (
        'f = (n:int64 start:int64 xs:array<int64>):>int64 => {\n'
        '    let dist:array<int64> = fill(0 n)\n'
        '    if not (0 <=? start <? n) return 0\n'
        '    dist[start] = 1\n'
        '    let t:int64 = 0\n'
        '    loop x in xs {\n'
        '        t = dist[x]\n'
        '        dist[start] = 2\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => printl(f(5 2 [1 2]))\n'
    )
    found = '\n'.join(messages(client, tmp_path, source, later=True))
    assert 'cannot prove index is in bounds: `dist[x]`' in found, found
    assert 'may have changed' not in found, found


def test_a_push_is_still_blamed_for_a_length(client, tmp_path):
    source = (
        'f = (xs:array<int64> k:int64):>int64 => {\n'
        '    let out = xs\n'
        '    if not (0 <=? k <? out.length) return 0\n'
        '    out.clear()\n'
        '    out[k]\n'
        '}\n'
        'main = () => printl(f([1 2] int64(args.length)))\n'
    )
    found = '\n'.join(messages(client, tmp_path, source, later=True))
    assert 'out.length' in found and 'this call' in found or 'may have changed' in found or 'is 0 after' in found, found


def test_a_loop_is_not_blamed_for_a_value_it_leaves_alone(client, tmp_path):
    source = (
        'f = (n:int64 m:int64 seed:int64):>array<int64> => {\n'
        '    let out:array<int64> = fill(0 n)\n'
        '    let state = seed\n'
        '    loop i in [0..m) {\n'
        '        state = (state*48271 + 11) and 0x7fffffff\n'
        '        out[state % n] = i\n'
        '    }\n'
        '    out\n'
        '}\n'
        'main = () => printl(f(int64(args.length) 20 42))\n'
    )
    found = '\n'.join(messages(client, tmp_path, source, later=True))
    assert 'cannot prove divisor is nonzero' in found, found
    assert 'this loop may change the value' not in found, found
