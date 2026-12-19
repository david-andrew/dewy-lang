"""`check --obligations` leaves out a `$runtime_checks` callee's check that every call meets: while
the callee is decided, a check its facts leave open is lifted to its entry values as a
same-module helper's precondition would be (compiler/facts_preconds.dewy fact_soft_lift_index,
reached from facts_capture.dewy, facts_arrays.dewy and facts_text.dewy, its visits counted in
directive_rules.dewy dir_defer, its state in facts_guards.dewy); once every body is decided, each
caller is decided again, tentatively, with a probe at each call (facts_lifecycle.dewy
fact_soft_verify, the calls kept in the slice by facts_slice_prep.dewy). A check is left out only
when every call gives each of its atoms and every visit of it lifted. A caller that does not meet
it, a callee used as a value or called from another module, a recursive call, a loop's index and an
index that differs by path keep their checks; a check that starts where the left-out one does
stays.
"""
import subprocess

from tests.support import compiler  # noqa: F401


def obligations(compiler, tmp_path, source, lib=None):
    if lib is not None:
        (tmp_path / 'lib.dewy').write_text(lib)
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', '--obligations', path], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    return sorted(line.rsplit('/', 1)[-1] for line in result.stdout.splitlines() if 'runtime check' in line)


MET = '''$runtime_checks
at = (xs:array<int> i:int):>int => xs[i]
second = (xs:array<int>):>int => xs[1]
both = (xs:array<int> i:int):>int => xs[0] + xs[i]
main = () => {
    let a = [1 2 3]
    printl(at(a 2) + at(a 0) + second(a) + second([5 6]) + both(a 9))
}
'''


def test_checks_every_call_meets_are_left_out(compiler, tmp_path):
    assert obligations(compiler, tmp_path, MET) == [
        'main.dewy:4:46: runtime check: index is in bounds: `xs[i]` needs `0 <=? i <? xs.length` ($runtime_checks)',
    ]


def test_a_call_that_does_not_meet_it_keeps_the_check(compiler, tmp_path):
    source = MET.replace('second([5 6])', 'second([5])').replace('both(a 9)', 'both(a 1)')
    assert obligations(compiler, tmp_path, source) == [
        'main.dewy:3:34: runtime check: index is in bounds: `xs[1]` needs `xs.length >? 1` ($runtime_checks)',
    ]


def test_a_callee_used_as_a_value_keeps_its_checks(compiler, tmp_path):
    source = '''$runtime_checks
second = (xs:array<int>):>int => xs[1]
main = () => {
    let f:(xs:array<int>:>int) = @second
    printl(second([1 2]) + f([3 4]))
}
'''
    assert obligations(compiler, tmp_path, source) == [
        'main.dewy:2:34: runtime check: index is in bounds: `xs[1]` needs `xs.length >? 1` ($runtime_checks)',
    ]


def test_callers_in_another_module_recursion_loops_and_paths_keep_their_checks(compiler, tmp_path):
    lib = '''$runtime_checks
pick = (xs:array<int> i:int):>int => xs[i]
inner = ():>int => pick([1 2 3] 1)
'''
    source = '''$runtime_checks
from p"lib.dewy" import (pick inner)
down = (xs:array<int> i:int):>int => if i <=? 0 {xs[0]} else {down(xs i - 1)}
walk = (xs:array<int> n:int):>int => {
    let total = 0
    loop k in [0..n) {total += xs[k]}
    total
}
moved = (xs:array<int> i:int flag:bool):>int => {
    let j = i
    if flag {j = i + 5}
    xs[j]
}
main = () => {
    let a = [1 2 3]
    printl(pick(a 2) + inner() + down(a 2) + walk(a 3) + moved(a 0 false))
}
'''
    assert obligations(compiler, tmp_path, source, lib) == [
        'lib.dewy:2:38: runtime check: index is in bounds: `xs[i]` needs `0 <=? i <? xs.length` ($runtime_checks)',
        'main.dewy:12:5: runtime check: index is in bounds: `xs[j]` needs `0 <=? j <? xs.length` ($runtime_checks)',
        'main.dewy:3:50: runtime check: index is in bounds: `xs[0]` needs `xs.length >? 0` ($runtime_checks)',
        'main.dewy:6:32: runtime check: index is in bounds: `xs[k]` needs `xs.length >? k` ($runtime_checks)',
    ]


def test_a_check_starting_at_the_same_place_stays(compiler, tmp_path):
    source = '''$runtime_checks
octets = (values:array<uint8>) => values[0] + values[1]
main = () => printl(octets([20 22]))
'''
    lines = obligations(compiler, tmp_path, source)
    assert lines == [
        'main.dewy:2:35: runtime check: `values[0] + values[1]` fits in uint8: it could be larger than `uint8.max` ($runtime_checks)',
    ], lines
