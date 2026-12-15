"""A change on one path of a join is named when it undid what was needed.

Covers compiler/facts_joins.dewy (fj_join_tomb keeps the changing path's tombstone, marked with
FACT_JOIN_TOMB from compiler/refinement_types.dewy), compiler/witness_ops.dewy (wit_relation names
a carried tombstone only where the relation held for the replaced value; the index report drops the
branch note then) and compiler/facts_maps.dewy (fact_map_key_lost reads a carried event).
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


POP = (
    'f = (xs:array<int> i:int c:bool):>int => {\n'
    '    if i <? 0 or i >=? xs.length {return 0}\n'
    '    if c { xs.pop(); }\n'
    '    xs[i]\n'
    '}\n'
    'main = () => { printl(f([1 2] 0 true)) }\n'
)


def test_pop_on_one_path_is_named(client, tmp_path):
    out = check(tmp_path, 'pop.dewy', POP)
    assert 'pop.dewy:3:12: note: `xs.length` may have changed at this pop' in out, out
    assert 'the check on line 2 established `xs.length >? i` before the pop on line 3' in out, out
    assert 'path through this' not in out, out

    found = messages(client, tmp_path, POP, name='pop_lsp.dewy', later=True)
    text = '\n'.join(found)
    assert 'note: `xs.length` may have changed at this pop' in text, found


def test_write_that_establishes_is_not_named(tmp_path):
    out = check(tmp_path, 'write.dewy', (
        'f = (x:int c:bool):>int => {\n'
        '    let y = x\n'
        '    if c { y = 3 }\n'
        '    let z:0..9 = y\n'
        '    z\n'
        '}\n'
        'main = () => { printl(f(3 true)) }\n'))
    assert 'may have changed' not in out, out
    assert 'write.dewy:3:5: note: it does not hold on a path through this branch' in out, out


def test_key_written_on_one_path_is_named(tmp_path):
    out = check(tmp_path, 'key.dewy', (
        'main = () => {\n'
        '    let counts:dict<string int64> = []\n'
        '    let k = "a"\n'
        '    if k not in? counts counts[k] = 0\n'
        '    if args.length >? 3 { k = "b" }\n'
        '    counts[k] += 1\n'
        '}\n'))
    assert 'key.dewy:5:27: note: `k in? counts` held before this assignment, not after it' in out, out
