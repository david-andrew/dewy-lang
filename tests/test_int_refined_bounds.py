"""Regression tests for exact_count_refined path-atom length bounds."""
import subprocess

import pytest

from tests.support import build_case_batch, compiler  # noqa: F401
from tests.waiting import patience


RUNTIME_CASES = {
    'refined_length_param_counter': '''
$runtime_checks

scan_nested = (src:array<uint8> start:int64<0 <=? start and start <=? src.length> stop:int64<(<=? src.length)>):>int64 => {
    let i = start + 2
    let depth = 1
    loop i <? stop and i + 1 <? stop {
        if src[i] =? uint8(35) and src[i + 1] =? uint8(123) {
            depth += 1
            i += 2
        } else if src[i] =? uint8(125) and src[i + 1] =? uint8(35) {
            depth -= 1
            i += 2
            if depth =? 0 {return int64(i)}
        } else {
            i += 1
        }
    }
    -1
}

main = ():>void => {
    let s = [uint8(35) uint8(123) uint8(97) uint8(35) uint8(123) uint8(98) uint8(125) uint8(35) uint8(125) uint8(35)]
    $runtime_assert (scan_nested(s 0 s.length) =? 10)
}
''',
    'refined_return_bound': '''
$runtime_checks

find_end = (src:array<uint8> start:int64<0 <=? start and start <=? src.length>):>int64<r => -1 <=? r and r <=? src.length> => {
    let i = start
    loop i <? src.length {
        if src[i] =? uint8(10) {return int64(i)}
        i += 1
    }
    -1
}

main = ():>void => {
    let s = [uint8(65) uint8(66) uint8(10) uint8(67)]
    let e = find_end(s 0)
    let next = e + 1
    $runtime_assert (next =? 3)
}
''',
    'refined_no_assumed_bounds': '''
$no_assumed_bounds

scan_open = (src:array<uint8> start:int64<0 <=? start and start <=? src.length>):>int => {
    let i = start + 2
    loop i <? src.length {i += 1}
    i
}

main = ():>void => {
    let s = [uint8(1) uint8(2) uint8(3) uint8(4)]
    $runtime_assert (scan_open(s 0) =? 4)
}
''',
}


@pytest.mark.core_quick
@pytest.mark.parametrize('target', ['native', 'wasm'])
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_int_refined_bounds_runtime(compiler, tmp_path, target, release):
    body = [f'case_{i}()' for i in range(len(RUNTIME_CASES))]
    cmd, err = build_case_batch(compiler, tmp_path, RUNTIME_CASES, body, release, target)
    assert cmd is not None, err
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr


@pytest.mark.core_quick
def test_int_refined_bounds_no_bigint_ir(compiler, tmp_path):
    src = tmp_path / 'refined_ir.dewy'
    src.write_text('''$runtime_checks
scan_nested = (src:array<uint8> start:int64<0 <=? start and start <=? src.length> stop:int64<(<=? src.length)>):>int64<overflow='wrap'> => {
    let i = start + 2
    let depth = 1
    loop i <? stop and i + 1 <? stop {
        if src[i] =? uint8(35) and src[i + 1] =? uint8(123) {
            depth += 1
            i += 2
        } else if src[i] =? uint8(125) and src[i + 1] =? uint8(35) {
            depth -= 1
            i += 2
            if depth =? 0 {return int64<overflow='wrap'>(i)}
        } else {
            i += 1
        }
    }
    -1
}
main = ():>void => {
    let s = fill(uint8(97) 20)
    printl"{scan_nested(s 0 s.length)}"
}
''')
    res = subprocess.run([compiler, 'build', '--release', '--ir', src], capture_output=True, text=True, timeout=patience(30))
    assert res.returncode == 0, res.stdout + res.stderr
    ir = res.stdout
    for helper in ('__mi_big', '__mi_word', '__mi_words', '__mi_compare', '__mi_add', '__mi_sub', '__mi_signed'):
        assert f'fn f_{helper}_' not in ir, f'unexpected bigint helper {helper} in release IR'


@pytest.mark.core_quick
def test_int_refined_bounds_no_assumed_bounds_opt_out(compiler, tmp_path):
    src = tmp_path / 'refined_nab.dewy'
    src.write_text('''$no_assumed_bounds
scan_open = (src:array<uint8> start:int64<0 <=? start and start <=? src.length>):>int => {
    let i = start + 2
    loop i <? src.length {i += 1}
    i
}
main = ():>void => {
    let s = fill(uint8(97) 20)
    printl"{scan_open(s 0)}"
}
''')
    res = subprocess.run([compiler, 'build', '--release', '--ir', src], capture_output=True, text=True, timeout=patience(30))
    assert res.returncode == 0, res.stdout + res.stderr
    assert 'fn f___mi_big_' in res.stdout, 'expected $no_assumed_bounds to disable length-refinement bound'
