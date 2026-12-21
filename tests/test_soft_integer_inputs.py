"""Callers' integer ranges are evidence for the obligation report only."""

from tests.support import compiler  # noqa: F401
from tests.test_soft_runtime_preconditions import obligations


def test_all_scalar_calls_and_only_their_bounds(compiler, tmp_path):
    src = '''$runtime_checks
area = (w:int64 h:int64):>int64 => w*h
main = () => printl(area(6 7) area(h=3 w=-10))
'''
    assert obligations(compiler, tmp_path, src) == []
    for bad in ('area(int64.max 2)', 'area(int64.min 2)', 'area(2 int64.max)'):
        got = obligations(compiler, tmp_path, src.replace('area(h=3 w=-10)', bad))
        assert len(got) == 1 and 'fits in int64' in got[0]


def test_record_fields_have_independent_ranges(compiler, tmp_path):
    src = '''$runtime_checks
Point:type = [x:int64 y:int64]
scale = (p:Point k:int64):>Point => Point[p.x*k p.y*k]
main = () => {
    let p = Point[10 11]
    printl(scale(p 2) scale(Point[-1 0] 3))
}
'''
    assert obligations(compiler, tmp_path, src) == []
    for field, value in (('x', 'int64.min 0'), ('y', '-1 int64.max')):
        got = obligations(compiler, tmp_path, src.replace('-1 0', value))
        assert len(got) == 1 and f'p.{field}' in got[0]


def test_a_missing_argument_bound_cannot_be_skipped(compiler, tmp_path):
    src = '''$runtime_checks
twice = (x:int64):>int64 => x*2
forward = (n:int64):>int64 => twice(n)
main = () => printl(twice(20) forward(int64.max))
'''
    assert any('x*2' in line for line in obligations(compiler, tmp_path, src))


def test_indirect_or_cross_module_call_retains_check(compiler, tmp_path):
    lib = '''$runtime_checks
twice = (x:int64):>int64 => x*2
inner = ():>int64 => twice(2)
'''
    imported = '''$runtime_checks
from p"lib.dewy" import (inner twice)
main = () => printl(inner() twice(int64.max))
'''
    assert any('x*2' in line for line in obligations(compiler, tmp_path, imported, lib))
    indirect = lib + 'main = () => {let f:(x:int64:>int64) = @twice printl(inner() f(int64.max))}\n'
    assert any('x*2' in line for line in obligations(compiler, tmp_path, indirect))


def test_unchanged_input_does_not_bound_a_later_write(compiler, tmp_path):
    src = '''$runtime_checks
twice = (x:int64):>int64 => {
    x = int64.max
    x*2
}
main = () => printl(twice(1))
'''
    assert any('fits in int64' in line for line in obligations(compiler, tmp_path, src))


def test_snapshot_precedes_the_later_argument(compiler, tmp_path):
    src = '''$runtime_checks
Box:type = [value:int64]
twice = (p:Box ignored:int64):>int64 => p.value*2
main = () => {
    let b = Box[int64.max]
    printl(twice(b {b.value=1 0}))
}
'''
    assert any('fits in int64' in line for line in obligations(compiler, tmp_path, src))


def test_exact_sum_checked_against_both_byte_endpoints(compiler, tmp_path):
    src = '''$runtime_checks
byte_value = (n:int64):>uint8 => uint8(int(n) + 1)
main = () => printl(byte_value(-1) byte_value(254))
'''
    assert obligations(compiler, tmp_path, src) == []
    for bad in ('255', '-2'):
        got = obligations(compiler, tmp_path, src.replace('254', bad))
        assert len(got) == 1 and 'fits in uint8' in got[0]


def test_loop_visits_and_recursive_calls_must_also_fit(compiler, tmp_path):
    src = '''$runtime_checks
twice = (n:int64):>int64 => n*2
main = () => {
    let n:int64 = 1
    loop i in [0..2) {
        printl(twice(n))
        n = int64.max
    }
}
'''
    assert any('fits in int64' in line for line in obligations(compiler, tmp_path, src))
    recursive = '''$runtime_checks
twice = (n:int64):>int64 => if n =? 1 {twice(int64.max)} else {n*2}
main = () => printl(twice(1))
'''
    assert any('fits in int64' in line for line in obligations(compiler, tmp_path, recursive))


def test_an_unknown_field_widens_only_its_own_range(compiler, tmp_path):
    src = '''$runtime_checks
Point:type = [x:int64 y:int64]
scale = (p:Point):>Point => Point[p.x*2 p.y*2]
forward = (x:int64):>Point => scale(Point[x 2])
main = () => printl(scale(Point[3 4]) forward(int64.max))
'''
    got = obligations(compiler, tmp_path, src)
    assert len(got) == 1 and 'p.x*2' in got[0]


def test_independent_bounds_do_not_invent_a_correlation(compiler, tmp_path):
    src = '''$runtime_checks
product = (x:int64 y:int64):>int64 => x*y
main = () => printl(product(int64.max 1) product(1 int64.max))
'''
    # Both calls fit, but their independent intervals also include max*max.
    # The probe must not assume an argument correlation it never established.
    assert any('x*y' in line for line in obligations(compiler, tmp_path, src))
