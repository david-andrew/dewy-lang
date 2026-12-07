"""Gamesweep compiler fixes show cleanly in LSP."""
# Covers compiler/aggregate_sources.dewy, compiler/witness_ops.dewy, compiler/facts_pushes.dewy, compiler/float_ops.dewy, compiler/facts_capture.dewy.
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


def test_gamesweep_fixes_in_lsp(client, tmp_path):
    # 1. Fixed-size fill() rejects wrong constant expression counts.
    bad_fill = (
        'const W = 4\n'
        'const H = 4\n'
        'main = () => {\n'
        '    let g:array<uint8 length=16> = fill(uint8(0) W * H + 1)\n'
        '    printl(g.length)\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_fill, name='bad_fill.dewy', later=True)
    assert any('needs the count 16 here' in m for m in found), found

    # 2. Witness tombstone note includes `is N` instead of a double space.
    witness_note = (
        'probe = (xs:array<int>):>int => {\n'
        '    let closed = fill(false 16)\n'
        '    let k = 0\n'
        '    loop k <? xs.length {\n'
        '        let cur = xs[k]\n'
        '        if cur >=? 0 {\n'
        '            if closed[cur] { break }\n'
        '            closed[cur] = true\n'
        '        }\n'
        '        k += 1\n'
        '    }\n'
        '    k\n'
        '}\n'
        'main = () => printl(probe([0 1]))\n'
    )
    found = messages(client, tmp_path, witness_note, name='witness_note.dewy', later=True)
    assert any('`closed.length` is 16 after this loop' in m for m in found), found
    assert not any('`closed.length`  after this loop' in m for m in found), found

    # 3. Short counted push loop inside sorted(key=...) still reports bounds error.
    bad_lambda = (
        'main = ():>void => {\n'
        '    let rolls:array<int> = []\n'
        '    loop i in [0..5) { rolls.push(i * 10) }\n'
        '    let order = [0 1 2 3 4 5]\n'
        '    order = order.sorted(key=(idx:int) => -rolls[idx])\n'
        '    printl(order[0])\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_lambda, name='bad_lambda.dewy', later=True)
    assert any('cannot prove index is in bounds' in m for m in found), found

    # 4. sin() on an unconstrained float64 angle still reports possible NaN.
    bad_float = (
        'from units import rad\n'
        'f = (x:float64):>int => int(round(sin(x * rad) * 8.0))\n'
        'main = () => printl(f(1.0))\n'
    )
    found = messages(client, tmp_path, bad_float, name='bad_float.dewy', later=True)
    assert any('could be NaN' in m for m in found), found

    # 5. Out-of-bounds index on a 30-record literal reports exact length 30.
    rows = '\n'.join(['        Unit[1 0 0 0 0 0 0 0 0]'] * 30)
    bad_lit = (
        'Unit:type = [a:int b:int c:int d:int e:int f:int g:int h:int k:int]\n'
        'main = ():>void => {\n'
        '    let units = [\n' + rows + '\n    ]\n'
        '    printl(units[30].a)\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_lit, name='bad_lit.dewy', later=True)
    assert any('`units.length` is 30' in m for m in found), found

    # All five fixed patterns pass cleanly with no diagnostics.
    ok_all = (
        'from units import rad\n'
        'const W = 4\n'
        'const H = 4\n'
        'Unit:type = [a:int b:int c:int d:int e:int f:int g:int h:int k:int]\n'
        'main = ():>void => {\n'
        '    let g:array<uint8 length=16> = fill(uint8(0) W * H)\n'
        '    let rolls:array<int> = []\n'
        '    loop i in [0..6) { rolls.push(i * 10) }\n'
        '    let order = [0 1 2 3 4 5]\n'
        '    order = order.sorted(key=(idx:int) => -rolls[idx])\n'
        '    let r = rng(42)\n'
        '    let a = int(floor(r.next_float * 40.0))\n'
        '    let b = int(round(sin(1.0 * rad) * 8.0))\n'
        '    let units = [\n' + rows + '\n    ]\n'
        '    let total = 0\n'
        '    loop i in [0..30) { total += units[i].a }\n'
        '    printl"{g.length} {order[0]} {a} {b} {total}"\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_all, name='ok_gamesweep.dewy', later=False)
    assert not ok_found, ok_found
