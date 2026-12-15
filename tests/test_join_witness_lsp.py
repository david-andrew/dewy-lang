"""A failed proof's note names where its fact was lost, in the CLI and in LSP diagnostics.

Covers compiler/facts_joins.dewy (a join that loses nothing keeps the value's own cause),
compiler/facts_maps.dewy (fact_map_key_lost) and compiler/witness_ops.dewy (wit_key_replaced).
"""
import subprocess
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest
from tests.waiting import patience


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def check(tmp_path, name, source):
    path = tmp_path / name
    path.write_text(source)
    checked = subprocess.run([compiler_path(), 'check', path], text=True, capture_output=True, timeout=patience(60))
    assert checked.returncode != 0
    return checked.stdout + checked.stderr


KEY = (
    'main = () => {\n'
    '    let counts:dict<string int64> = []\n'
    '    let k = "a"\n'
    '    if k not in? counts counts[k] = 0\n'
    '    k = "b"\n'
    '    counts[k] += 1\n'
    '}\n'
)

PARAMETER = (
    'Move:type = [src:0..63]\n'
    'pawn = (sq:int side:int @moves:array<Move>):>void => {\n'
    '    let start_rank = if side =? 1 1 else 6\n'
    '    if sq // 8 =? start_rank { moves.push(Move[sq]) }\n'
    '}\n'
    'main = () => {\n'
    '    let moves:array<Move> = []\n'
    '    pawn(12 1 @moves)\n'
    '    printl(moves.length)\n'
    '}\n'
)


def test_reassigned_key_names_the_assignment(client, tmp_path):
    out = check(tmp_path, 'key.dewy', KEY)
    assert 'cannot prove the key is in the dictionary' in out, out
    assert 'key.dewy:5:5: note: `k in? counts` held before this assignment, not after it' in out, out
    assert 'path through this' not in out, out

    found = messages(client, tmp_path, KEY, name='key_lsp.dewy', later=True)
    text = '\n'.join(found)
    assert 'note: `k in? counts` held before this assignment, not after it' in text, found


def test_unchecked_key_names_no_assignment(tmp_path):
    source = KEY.replace('    if k not in? counts counts[k] = 0\n', '')
    out = check(tmp_path, 'unchecked.dewy', source)
    assert 'cannot prove the key is in the dictionary' in out, out
    assert 'held before' not in out, out


def test_untouched_parameter_blames_no_branch(client, tmp_path):
    out = check(tmp_path, 'pawn.dewy', PARAMETER)
    assert 'cannot prove refinement `sq <=? 63`' in out, out
    assert 'path through this' not in out, out

    found = messages(client, tmp_path, PARAMETER, name='pawn_lsp.dewy', later=True)
    text = '\n'.join(found)
    assert 'cannot prove refinement `sq <=? 63`' in text, found
    assert 'path through this' not in text, found


def test_branch_that_never_establishes_is_named(tmp_path):
    source = (
        'f = (x:int c:bool):>int => {\n'
        '    let y = x\n'
        '    if c { y = 3 }\n'
        '    let z:0..9 = y\n'
        '    z\n'
        '}\n'
        'main = () => { printl(f(3 true)) }\n'
    )
    out = check(tmp_path, 'branch.dewy', source)
    assert 'branch.dewy:3:5: note: it does not hold on a path through this branch' in out, out
