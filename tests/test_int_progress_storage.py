import subprocess
import pytest
from tests.support import build_case_batch, compiler  # noqa: F401
from tests.waiting import patience


RUNTIME_CASES = {
    'counter_inc_and_step': '''
$runtime_checks

count_pos = (xs:array<int64>):>int => {
    let k = 0
    loop x in xs {
        if x >? 0 {k += 1}
        else if x <? -5 {k -= 2}
    }
    k
}

main = ():>void => {
    $runtime_assert (count_pos([1 -10 2 3 0 -6]) =? -1)
    $runtime_assert (count_pos([5 5 5]) =? 3)
}
''',
    'countdown_ge_zero': '''
$runtime_checks

rev_sum = (xs:array<int64>):>int64<overflow='wrap'> => {
    let s:int64<overflow='wrap'> = 0
    let i = xs.length - 1
    loop i >=? 0 {
        s += xs[i]
        i -= 1
    }
    s
}

main = ():>void => {
    $runtime_assert (rev_sum([10 20 30 40]) =? 100)
    $runtime_assert (rev_sum([]) =? 0)
}
''',
    'counter_reset_and_if_step': '''
$runtime_checks

scan_lines = (bs:array<uint8>):>[int int] => {
    let line = 1
    let col = 1
    loop b in bs {
        if b =? uint8(10) {
            line += 1
            col = 1
        } else {
            col = if b =? uint8(9) {col + 4} else {col + 1}
        }
    }
    [line col]
}

main = ():>void => {
    let [l c] = scan_lines([uint8(65) uint8(10) uint8(9) uint8(66)])
    $runtime_assert (l =? 2)
    $runtime_assert (c =? 6)
}
''',
    'counter_u8_sum': '''
$runtime_checks

sum_bytes = (bs:array<uint8>):>int => {
    let t = 0
    loop b in bs {t += b}
    t
}

main = ():>void => {
    $runtime_assert (sum_bytes([uint8(10) uint8(200) uint8(45)]) =? 255)
}
''',
    'exact_near_int64_boundaries': '''
$runtime_checks

bump = (start:int64):>int => {
    let k:int = start
    k += 1
    k
}

main = ():>void => {
    let hi = 9223372036854775807
    hi += 1
    $runtime_assert (hi - 9223372036854775807 =? 1)

    let lo = -9223372036854775807 - 1
    lo -= 1
    $runtime_assert (lo + 9223372036854775807 =? -2)

    let p = bump(9223372036854775807)
    $runtime_assert (p - 9223372036854775807 =? 1)

    let i = -9223372036854775807 - 1
    loop i >=? -9223372036854775807 - 1 {
        i -= 1
        break
    }
    $runtime_assert (i + 9223372036854775807 =? -2)
}
''',
    'exact_geometric_and_large_step': '''
$runtime_checks

main = ():>void => {
    let g = 1
    loop _ in [0..70) {g += g}
    $runtime_assert (g >? 9223372036854775807)
    $runtime_assert (g =? 1180591620717411303424)

    let a = 1
    let b = 1
    loop _ in [0..50) {
        a += b
        b += a
    }
    $runtime_assert (b >? 9223372036854775807)

    let big = 0
    loop _ in [0..20) {big += 1000000000000000000}
    $runtime_assert (big =? 20000000000000000000)
}
''',
    'no_assumed_bounds_runtime': '''
$no_assumed_bounds

work = (xs:array<int64>):>int => {
    let k = 0
    let i = xs.length - 1
    loop i >=? 0 {
        if xs[i] >? 0 {k += 1}
        i -= 1
    }
    k
}

main = ():>void => {
    $runtime_assert (work([1 -2 3 4]) =? 3)
}
''',
}


@pytest.mark.core_quick
@pytest.mark.parametrize('target', ['native', 'wasm'])
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_int_progress_storage_runtime(compiler, tmp_path, target, release):
    body = [f'case_{i}()' for i in range(len(RUNTIME_CASES))]
    cmd, err = build_case_batch(compiler, tmp_path, RUNTIME_CASES, body, release, target)
    assert cmd is not None, err
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr


@pytest.mark.core_quick
def test_int_progress_storage_no_bigint_ir(compiler, tmp_path):
    src = tmp_path / 'progress_ir.dewy'
    src.write_text('''$runtime_checks
work = (xs:array<int64> bs:array<uint8>):>int64<overflow='wrap'> => {
    let k = 0
    let i = xs.length - 1
    loop i >=? 0 {
        if xs[i] >? 0 {k += 1}
        i -= 1
    }
    let line = 1
    let col = 1
    let bsum = 0
    loop b in bs {
        bsum += b
        if b =? uint8(10) {line += 1; col = 1}
        else {col += 1}
    }
    int64<overflow='wrap'>(k + line + col + bsum)
}
main = ():>void => {
    let xs = fill(int64(2) 10)
    let bs = fill(uint8(65) 10)
    printl"{work(xs bs)}"
}
''')
    res = subprocess.run([compiler, 'build', '--release', '--ir', src], capture_output=True, text=True, timeout=patience(30))
    assert res.returncode == 0, res.stdout + res.stderr
    ir = res.stdout
    for helper in ('__mi_word', '__mi_words', '__mi_compare', '__mi_add', '__mi_sub', '__mi_signed'):
        assert f'fn f_{helper}_' not in ir, f'unexpected bigint helper {helper} in release IR'


@pytest.mark.core_quick
def test_int_progress_storage_no_assumed_bounds_opt_out(compiler, tmp_path):
    guarded = tmp_path / 'no_bounds_guarded.dewy'
    guarded.write_text('''$no_assumed_bounds
count_guarded = (xs:array<int64>):>int64<overflow='wrap'> => {
    let s:int64<overflow='wrap'> = 0
    let i = xs.length - 1
    loop i >=? 0 {
        s += xs[i]
        i -= 1
    }
    s
}
main = ():>void => {
    let xs = fill(int64(2) 10)
    printl"{count_guarded(xs)}"
}
''')
    res_g = subprocess.run([compiler, 'build', '--release', '--ir', guarded], capture_output=True, text=True, timeout=patience(30))
    assert res_g.returncode == 0, res_g.stdout + res_g.stderr
    assert 'fn f___mi_big_' not in res_g.stdout, 'exact i >=? 0 countdown should stay raw-word under $no_assumed_bounds'

    opened = tmp_path / 'no_bounds_open.dewy'
    opened.write_text('''$no_assumed_bounds
count_open = (n:int64):>int => {
    let k = 0
    let j:int64 = 0
    loop j <? n {
        k += 1
        j += 1
    }
    k
}
main = ():>void => {
    printl"{count_open(10)}"
}
''')
    res_o = subprocess.run([compiler, 'build', '--release', '--ir', opened], capture_output=True, text=True, timeout=patience(30))
    assert res_o.returncode == 0, res_o.stdout + res_o.stderr
    assert 'fn f___mi_big_' in res_o.stdout, 'expected $no_assumed_bounds to disable progress-axiom storage on count_open'
