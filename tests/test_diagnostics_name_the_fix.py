"""Unproven obligations name what to write, in the program's own terms, on the command line and in
the editor (its published diagnostic and its hover).

- compiler/witness_ops.dewy wit_key, compiler/facts_pools.dewy fact_pool_check: a dictionary,
  set or pool membership's headline names the membership it needs, `k in? d`.
- compiler/nd_contract_ops.dewy fact_nd_need, nd_relation_words, nd_words_repair: a shape
  contract said in words, or with an operand that has no spelling, is not pasted into an `if` or a
  `$runtime_assert` as code; the help says what to check. compiler/nd_slices.dewy names a matrix
  `m`, not its internal `m.shape`.
- compiler/float_ops.dewy ff_int_obligation: a float conversion's operand the checked tree cannot
  show is shown as written, `uint8(255.5*one)`.
- compiler/witness_ops.dewy wit_nd_need_report: an operation that needs a rank, `matrix*x`, says
  so rather than calling it an index.
- compiler/witness_ops.dewy wit_unpack_parameter_type: a parameter's pattern of unknown length
  gets its type with the length, `[a b]:array<array<int> length=2>`.
"""
import subprocess

import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_lsp_deadlock_channel_diagnostics import hover_at, publish
from tests.waiting import patience

CASES = {
    'dictionary': ('''lookup = (saved:dict<int64 int64> keys:array<int64 length=2>):>int64 => saved[keys[1]]
main = () => {
    printl(lookup([1->2] [3 1]))
}
''', 'cannot prove the key is in the dictionary: `keys[1] in? saved` may be false here',
        'help: guard this operation with `if keys[1] in? saved`'),
    'rank_operation': ('''apply = (matrix:NDArray<float64> x:array<float64>):>array<float64> => matrix*x
main = () => {
    printl(apply(reshape([1.0 2.0 3.0 4.0] 2 2) [1.0 1.0]))
}
''', 'cannot prove `matrix` has rank 2: it needs `matrix.length.length =? 2`',
        'help: check its rank first (`if matrix.length.length =? 2 …`)'),
    'set': ('''main = () => {
    let values = set([int64(20) 22])
    let first = values.pop(21)
    printl(first)
}
''', 'cannot prove the value is in the set: `21 in? values` may be false here',
        'help: guard the removal with `if 21 in? values`'),
    'pool': ('''Unit:type = [health:int64]
hit = (pool:Pool<Unit> handle:Handle):>int64 => pool[handle].health
main = () => {
    let pool = Pool<Unit>()
    let h = pool.add(Unit[10])
    printl(hit(pool h))
}
''', 'cannot prove the handle is in the pool: `handle in? pool` may be false here',
        'help: guard this operation with `if handle in? pool`'),
    'shape_words': ('''let m = reshape([loop i in [0..20) i] 4 5)
let rows = [3,1..0]
let cols = [0,2..4]
grow = ():>array<int64> => {
    rows = [0..0]
    [10 20 30]
}
main = () => {
    m[rows cols] .+= grow()
    printl(m[0 0])
}
''', 'cannot prove array shape/index contract: slice selectors fit m\'s rank and axis bounds',
        'help: bind the array to a name and check its rank and extents first (`.length.length`, `.length[0]`, …), '
        'or use `$runtime_checks` in this block to check them at run time'),
    'axis_words': ('''main = () => {
    let m = reshape([loop i in [0..6) float64(i)] 2 3)
    printl(mean(m 2))
}
''', "cannot prove array shape/index contract: the mean axis is below m's rank",
        'help: pass an axis below its rank, `m.length.length`, or check the axis against it first'),
    'float_written': ('''one = ():>float64 => 1.0
main = () => {
    printl(uint8(0.5*one()))
}
''', 'cannot prove `0.5*one()` fits in uint8', 'help: bind it first (`let v = 0.5*one()`)'),
    'unpack_parameter': ('''change = ([a b]:array<array<int64>>):>int64 => a.length + b.length
main = () => {
    printl(change([[1] [2]]))
}
''', 'cannot prove the length (unpacking requires exactly 2 elements): the length is unknown here',
        'help: give the parameter its length, `[a b]:array<array<int64> length=2>`: each caller then proves it'),
}


def check(tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    run = subprocess.run([str(compiler_path()), 'check', str(path)], capture_output=True, text=True,
                         timeout=patience(60))
    return run.returncode, run.stderr + run.stdout


@pytest.mark.parametrize('name', sorted(CASES))
def test_cli_names_the_fix(tmp_path, name):
    source, headline, help_line = CASES[name]
    rc, text = check(tmp_path, name, source)
    assert rc != 0, text
    assert f'error: {headline}' in text, text
    assert help_line in text, text


def test_words_contract_has_no_code_snippet(tmp_path):
    rc, text = check(tmp_path, 'shape_words', CASES['shape_words'][0])
    assert '`if slice selectors' not in text and '$runtime_assert slice selectors' not in text, text
    assert 'm.shape' not in text, text


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


@pytest.mark.parametrize('name', sorted(CASES))
def test_editor_shows_the_fix(client, tmp_path, name):
    source, headline, help_line = CASES[name]
    path, diags = publish(client, tmp_path, f'{name}.dewy', source)
    # (the checks that prove the program run when the editor is quiet, and publish again)
    while not any(headline in d['message'] for d in diags):
        message = client.receive()
        if message.get('method') == 'textDocument/publishDiagnostics':
            diags = message['params']['diagnostics']
            break
    found = [d for d in diags if headline in d['message']]
    assert found, diags
    assert help_line.removeprefix('help: ') in found[0]['message'], found[0]
    assert help_line.removeprefix('help: ') in hover_at(client, path, found[0])
