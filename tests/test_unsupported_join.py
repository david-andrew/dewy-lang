"""A bound the checker could not follow ('unsupported') stays untrusted through joins and loops.

Covers compiler/facts_joins.dewy (fact_join_stamp), compiler/facts_loops.dewy (loop headers)
and compiler/facts_pushes.dewy (values pushed in a loop): the bound keeps its reason, so
proofs keep refusing it and the note names the operation, not the branch or loop. Paths
that narrow it differently make it 'join_unfollowed' (compiler/refinement_types.dewy):
compiler/exact_fact_transfer.dewy and compiler/facts_compare.dewy (fact_unfollowed) still
refuse it, and compiler/witness_ops.dewy names the join and offers the guard.
"""
import subprocess
from tests.test_core_editor_features import compiler_path
from tests.waiting import patience


def check(tmp_path, name, source):
    path = tmp_path / name
    path.write_text(source)
    checked = subprocess.run([compiler_path(), 'check', path], text=True, capture_output=True, timeout=patience(60))
    assert checked.returncode != 0
    return checked.stdout + checked.stderr


def test_join_keeps_the_operation_as_cause(tmp_path):
    out = check(tmp_path, 'branch.dewy', (
        'f = (a:int b:int c:bool):>int => {\n'
        '    let y = a xor b\n'
        '    let z = if c 1 else 2\n'
        '    let w:0..9 = y\n'
        '    w + z\n'
        '}\n'
        'main = () => { printl(f(3 2 true)) }\n'))
    assert 'cannot prove refinement `y <=? 9`' in out, out
    assert 'branch.dewy:2:13: note: the checker cannot follow this operation' in out, out
    assert 'path through this' not in out, out


def test_loop_header_keeps_the_operation_as_cause(tmp_path):
    out = check(tmp_path, 'loop.dewy', (
        'f = (a:int b:int n:int):>int => {\n'
        '    let y = a xor b\n'
        '    let t = 0\n'
        '    loop i in [0..n) { t += 1 }\n'
        '    let w:0..9 = y\n'
        '    w + t\n'
        '}\n'
        'main = () => { printl(f(3 2 4)) }\n'))
    assert 'loop.dewy:2:13: note: the checker cannot follow this operation' in out, out
    assert 'this loop may change the value' not in out, out


def test_pushed_unfollowed_values_stay_unproven(tmp_path):
    out = check(tmp_path, 'push.dewy', (
        'f = (a:int b:int n:int):>int => {\n'
        '    let xs:array<int> = []\n'
        '    loop i in [0..n) { xs.push(a xor b) }\n'
        '    if xs.length =? 0 {return 0}\n'
        '    let w:0..9 = xs[0]\n'
        '    w\n'
        '}\n'
        'main = () => { printl(f(3 2 4)) }\n'))
    assert 'cannot prove refinement `xs[0] <=? 9`' in out, out


def test_paths_that_narrow_it_name_the_join(tmp_path):
    out = check(tmp_path, 'narrowed.dewy', (
        'f = (a:int64 b:int64):>int64 => {\n'
        '    let result:int = (a + b) * 2\n'
        '    if int64.min <=? result or result <=? int64.max return result\n'
        '    return 0\n'
        '}\n'
        'main = () => { printl(f(1 2)) }\n'))
    assert 'cannot prove `result` fits in int64' in out, out
    assert 'narrowed.dewy:3:8: note: it does not hold on a path through this branch' in out, out
    assert 'check it first (`if int64.min <=? result and result <=? int64.max' in out, out
    assert 'cannot follow' not in out, out
