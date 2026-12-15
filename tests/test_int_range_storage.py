"""Regression tests for range-sized storage of bounded int locals (A2) and n // 2 bounds."""
import subprocess

import pytest

from tests.support import build_case_batch, compiler  # noqa: F401
from tests.waiting import patience


RUNTIME_CASES = {
    'bounded_int_patterns': '''
len_sub = (xs:array<int64>):>int64<overflow='wrap'> => {
    let s:int64<overflow='wrap'> = 0
    loop i in [0..xs.length) {
        let j = xs.length - 1 - i
        s += xs[j]
    }
    s
}

if_and_block = (xs:array<int64>):>int64<overflow='wrap'> => {
    let s:int64<overflow='wrap'> = 0
    loop x in xs {
        let sign = if x >? 3 {1} else if x <? 0 {-1} else {0}
        let shifted = {
            let d = sign + 2
            d * 3
        }
        s += shifted
    }
    s
}

min_max_abs = (xs:array<int64>):>int64<overflow='wrap'> => {
    let s:int64<overflow='wrap'> = 0
    loop i in [0..xs.length) {
        let lo = max(i - 3 0)
        let hi = min(i + 2 xs.length - 1)
        let span = abs(hi - lo)
        s += xs[lo] + xs[hi] + span
    }
    s
}

half_annotated = (xs:array<int64>):>int64<overflow='wrap'> => {
    let n = xs.length
    let h:int64 = n // 2
    let s:int64<overflow='wrap'> = 0
    loop i in [0..h) {
        s = s + xs[i] + xs[n - 1 - i]
    }
    s
}

main = ():>void => {
    let xs:array<int64> = [1 2 3 4 5]
    $runtime_assert (len_sub(xs) =? 15)
    $runtime_assert (if_and_block([-2 0 5]) =? (3 + 6 + 9))
    $runtime_assert (min_max_abs(xs) =? (1 + 3 + 2 + 1 + 4 + 3 + 1 + 5 + 4 + 1 + 5 + 4 + 2 + 5 + 3))
    $runtime_assert (half_annotated(xs) =? (1 + 5 + 2 + 4))
}
''',
    'exact_overflow_boundaries': '''
wide_write_covering = (a:int64 b:int64 flag:bool):>int => {
    let x = 0
    if flag { x = a + b }
    x
}

wide_abs_and_neg = (x:int64):>int => abs(x) + (-x)

wide_minmax = (a:int64 b:int64):>int => min(a + 10 b + 20) + max(a - 10 b - 20)

neg_floor_div = (n:int64):>int => {
    let q = n // 2
    let r = n % 2
    q * 2 + r
}

signed_range = ():>int => {
    let s = 0
    loop i in [-5..5] {
        let d = i - 3
        s = s + d
    }
    s
}

main = ():>void => {
    let imax:int64 = 9223372036854775807
    let imin:int64 = -9223372036854775807 - 1
    $runtime_assert (wide_write_covering(imax 1 true) =? 9223372036854775808)
    $runtime_assert (wide_write_covering(imax 1 false) =? 0)
    $runtime_assert (wide_abs_and_neg(imin) =? 18446744073709551616)
    $runtime_assert (wide_minmax(imax imax) =? 18446744073709551614)
    $runtime_assert (neg_floor_div(-7) =? -7)
    $runtime_assert (neg_floor_div(-6) =? -6)
    $runtime_assert (signed_range() =? -33)
}
''',
    'no_assumed_bounds_preserves_exactness': '''
$no_assumed_bounds

rev_sum = (xs:array<int64>):>int64<overflow='wrap'> => {
    let s:int64<overflow='wrap'> = 0
    loop i in [0..xs.length) {
        let j = xs.length - 1 - i
        s += xs[j]
    }
    s
}

main = ():>void => {
    $runtime_assert (rev_sum([10 20 30]) =? 60)
}
''',
}


@pytest.mark.core_quick
@pytest.mark.parametrize('target', ['native', 'wasm'])
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_int_range_storage_runtime(compiler, tmp_path, target, release):
    body = [f'case_{i}()' for i in range(len(RUNTIME_CASES))]
    cmd, err = build_case_batch(compiler, tmp_path, RUNTIME_CASES, body, release, target)
    assert cmd is not None, err
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr


@pytest.mark.core_quick
def test_int_range_storage_no_bigint_ir(compiler, tmp_path):
    src = tmp_path / 'ir_check.dewy'
    src.write_text('''$runtime_checks
work = (xs:array<int64>):>int64<overflow='wrap'> => {
    let n = xs.length
    let h:int64 = n // 2
    let s:int64<overflow='wrap'> = 0
    loop i in [0..h) {
        let j = n - 1 - i
        let lo = max(i - 3 0)
        let sign = if xs[lo] >? 0 {1} else {-1}
        s += xs[j] + sign
    }
    s
}
main = ():>void => {
    let xs = fill(int64(2) 10)
    printl"{work(xs)}"
}
''')
    res = subprocess.run([compiler, 'build', '--release', '--ir', src], capture_output=True, text=True, timeout=patience(30))
    assert res.returncode == 0, res.stdout + res.stderr
    ir = res.stdout
    for helper in ('__mi_word', '__mi_words', '__mi_compare', '__mi_add', '__mi_sub', '__mi_signed'):
        assert f'fn f_{helper}_' not in ir, f'unexpected bigint helper {helper} in release IR'
