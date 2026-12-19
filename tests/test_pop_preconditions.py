"""`xs.pop()` needs an element and `xs.pop(i)` an index in bounds. In a body whose checks lift
to its parameters, these lift as an index's does (compiler/facts_text.dewy fact_removal,
compiler/facts_preconds.dewy fact_precond_lift_index): a precondition each caller proves, or,
for a caller in another module, a check the caller's facts give. A pop shortens the array by
one, so an index after it needs one more element, and the message says so as a guard reads,
at the call (pc_call_atom_text) and in the callee's own module (pc_bound_text): `p.length >? 1`,
not `0 <? p.length - 1`.
"""
import subprocess

from tests.support import compiler

POPPER = '''popper = (@p:array<int64>):>int64 => {
    p.pop();
    p[0]
}
'''

TAKE = 'take = (@p:array<int64> i:int64):>int64 => p.pop(i)\n'

DROP = 'drop = (@p:array<int64>):>int64 => p.pop()\n'


def run(compiler, tmp_path, source, lib=None):
    if lib is not None:
        (tmp_path / 'lib.dewy').write_text(lib)
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True, cwd=tmp_path)


def accepted(compiler, tmp_path, source, out, lib=None):
    result = run(compiler, tmp_path, source, lib)
    assert result.returncode == 0, result.stderr
    assert result.stdout == out


def rejected(compiler, tmp_path, source, words, lib=None):
    result = run(compiler, tmp_path, source, lib)
    assert result.returncode != 0, result.stdout
    assert words in result.stderr, result.stderr


def test_pop_then_index_lifts_to_the_caller(compiler, tmp_path):
    accepted(compiler, tmp_path, POPPER + 'main = () => {\n    let b:array<int64> = [1 2]\n    printl(popper(@b))\n}\n', '1\n')


def test_pop_then_index_needs_two_elements(compiler, tmp_path):
    rejected(compiler, tmp_path, POPPER + 'main = () => {\n    let b:array<int64> = [1]\n    printl(popper(@b))\n}\n',
             'main.dewy:7:12: error: cannot prove precondition `p.length >? 1` for call to `popper`')


def test_pop_lifts_its_element(compiler, tmp_path):
    accepted(compiler, tmp_path, DROP + 'main = () => {\n    let b:array<int64> = [4]\n    printl(drop(@b))\n}\n', '4\n')


def test_pop_of_empty_is_rejected_at_the_call(compiler, tmp_path):
    rejected(compiler, tmp_path, DROP + 'main = () => {\n    let b:array<int64> = []\n    printl(drop(@b))\n}\n',
             'cannot prove precondition `0 <? p.length` for call to `drop`')


def test_pop_at_lifts_its_index(compiler, tmp_path):
    accepted(compiler, tmp_path, TAKE + 'main = () => {\n    let b:array<int64> = [1 2 3]\n    printl(take(@b 2))\n}\n', '3\n')


def test_pop_at_past_the_end_is_rejected(compiler, tmp_path):
    rejected(compiler, tmp_path, TAKE + 'main = () => {\n    let b:array<int64> = [1 2 3]\n    printl(take(@b 3))\n}\n',
             'cannot prove precondition `i <? p.length` for call to `take`')


def test_pop_under_a_branch_stays_in_the_body(compiler, tmp_path):
    rejected(compiler, tmp_path, '''maybe = (@p:array<int64> flag:bool):>int64 => {
    if flag {p.pop();}
    0
}
main = () => {
    let b:array<int64> = [1]
    printl(maybe(@b true))
}
''', "main.dewy:2:14: error: cannot prove pop() has an element to remove: `p.pop()` needs `p.length >? 0`")


def test_other_module_caller_gives_both_checks(compiler, tmp_path):
    lib = '$runtime_checks\n' + POPPER
    head = 'from p"lib.dewy" import (popper)\nmain = () => {\n'
    accepted(compiler, tmp_path, head + '    let b:array<int64> = [1 2]\n    if b.length >? 1 {printl(popper(@b))}\n}\n', '1\n', lib)
    rejected(compiler, tmp_path, head + '    let b:array<int64> = [1]\n    if b.length >? 0 {printl(popper(@b))}\n}\n',
             'calling `popper` may panic: it needs `b.length >? 1`, which it checks at run time', lib)
