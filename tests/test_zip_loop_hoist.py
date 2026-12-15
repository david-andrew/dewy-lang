"""Regression tests for hoisting partner length checks out of range-led zip loops."""
import re
import subprocess

import pytest

from tests.support import build_case_batch, compiler  # noqa: F401
from tests.waiting import patience


RUNTIME_CASES = {
    'zip_same_array_and_runtime_checks': '''
$runtime_checks

sum_zip = (xs:array<int64>):>int64<overflow='wrap'> => {
    let s:int64<overflow='wrap'> = 0
    loop i in [0..xs.length) and x in xs {
        s += x + i
    }
    s
}

main = ():>void => {
    $runtime_assert (sum_zip([10 20 30 40]) =? 106)
    $runtime_assert (sum_zip([]) =? 0)
}
''',
    'zip_varying_partner_lengths': '''
$runtime_checks

zip_n = (n:int64 xs:array<int64>):>int64 => {
    let acc:int64 = 0
    loop i in [0..n) and x in xs {
        acc += x * 10 + i
    }
    acc
}

main = ():>void => {
    $runtime_assert (zip_n(10 [1 2 3]) =? 63)
    $runtime_assert (zip_n(2 [1 2 3 4]) =? 31)
    $runtime_assert (zip_n(5 []) =? 0)
    $runtime_assert (zip_n(0 [1 2 3]) =? 0)
    $runtime_assert (zip_n(-3 [1 2 3]) =? 0)
}
''',
    'zip_nonzero_and_negative_start': '''
$runtime_checks

zip_shifted = (lo_neg:bool n:int64 xs:array<int64>):>int64 => {
    let acc:int64 = 0
    if lo_neg {
        loop i in [-5..n) and x in xs {
            acc += x + i
        }
    } else {
        loop i in [3..n) and x in xs {
            acc += x + i
        }
    }
    acc
}

main = ():>void => {
    # [-5..5) with 3 elements -> i = -5,-4,-3; x = 10,20,30 -> sum = 48
    $runtime_assert (zip_shifted(true 5 [10 20 30]) =? 48)
    # [-5..-2) with 10 elements -> i = -5,-4,-3; x = 1,2,3 -> sum = -6
    $runtime_assert (zip_shifted(true -2 [1 2 3 4 5]) =? -6)
    # [3..10) with 2 elements -> i = 3,4; x = 100,200 -> sum = 307
    $runtime_assert (zip_shifted(false 10 [100 200]) =? 307)
    # [3..2) empty range -> 0
    $runtime_assert (zip_shifted(false 2 [100 200]) =? 0)
}
''',
    'zip_inclusive_ranges': '''
$runtime_checks

zip_inc = (hi:int64 xs:array<int64>):>int64 => {
    let acc:int64 = 0
    loop i in [0..hi] and x in xs {
        acc += x + i
    }
    acc
}

zip_inc_neg = (hi:int64 xs:array<int64>):>int64 => {
    let acc:int64 = 0
    loop i in [-2..hi] and x in xs {
        acc += x + i
    }
    acc
}

main = ():>void => {
    $runtime_assert (zip_inc(4 [10 20 30]) =? 63)
    $runtime_assert (zip_inc(1 [10 20 30 40]) =? 31)
    $runtime_assert (zip_inc(4 []) =? 0)
    $runtime_assert (zip_inc(-1 [10 20]) =? 0)
    $runtime_assert (zip_inc_neg(2 [10 20 30]) =? 57)
    $runtime_assert (zip_inc_neg(0 [10 20 30 40 50]) =? 57)
}
''',
    'zip_multi_partners_and_nested': '''
$runtime_checks

zip2 = (n:int64 xs:array<int64> ys:array<int64>):>int64 => {
    let acc:int64 = 0
    loop i in [0..n) and x in xs and y in ys {
        acc += i + x + y
    }
    acc
}

nested = (rows:array<array<int64>>):>int64 => {
    let total:int64 = 0
    loop r in [0..rows.length) and row in rows {
        loop c in [0..row.length) and v in row {
            total += (r + 1) * v + c
        }
    }
    total
}

main = ():>void => {
    $runtime_assert (zip2(10 [1 2 3 4] [10 20]) =? 34)
    $runtime_assert (zip2(10 [1 2] [10 20 30 40]) =? 34)
    $runtime_assert (zip2(1 [1 2 3] [10 20 30]) =? 11)
    $runtime_assert (zip2(10 [] [10 20]) =? 0)
    $runtime_assert (nested([[1 2] [3 4 5]]) =? (1 + 2 + 1) + (6 + 8 + 1 + 10 + 2))
}
''',
    'zip_condition_before_partner_keeps_order': '''
$runtime_checks

bump = (@hits:int64 i:int64):>bool => {
    hits += 1
    i <? 10
}

main = ():>void => {
    let hits:int64 = 0
    let sum:int64 = 0
    let xs:array<int64> = [10 20]
    loop i in [0..5) and bump(@hits i) and x in xs {
        sum += x
    }
    $runtime_assert (sum =? 30)
    # Must still call bump on i = 2 before discovering xs is exhausted.
    $runtime_assert (hits =? 3)
}
''',
}


@pytest.mark.core_quick
@pytest.mark.parametrize('target', ['native', 'wasm'])
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_zip_loop_hoist_runtime(compiler, tmp_path, target, release):
    body = [f'case_{i}()' for i in range(len(RUNTIME_CASES))]
    cmd, err = build_case_batch(compiler, tmp_path, RUNTIME_CASES, body, release, target)
    assert cmd is not None, err
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr


@pytest.mark.core_quick
@pytest.mark.parametrize('runtime_checks', [False, True], ids=['facts', 'runtime_checks'])
def test_zip_loop_no_inner_partner_check_ir(compiler, tmp_path, runtime_checks):
    header = '$runtime_checks\n' if runtime_checks else ''
    src = tmp_path / 'zip_ir.dewy'
    src.write_text(f'''{header}work_zip = (xs:array<int64> ys:array<int64>):>int64<overflow='wrap'> => {{
    let s:int64<overflow='wrap'> = 0
    loop i in [0..xs.length) and x in xs and y in ys {{
        s += x + y + i
    }}
    s
}}
main = ():>void => {{
    let xs = fill(int64(3) 100)
    let ys = fill(int64(5) 100)
    printl"{{work_zip(xs ys)}}"
}}
''')
    res = subprocess.run([compiler, 'build', '--release', '--ir', src], capture_output=True, text=True, timeout=patience(30))
    assert res.returncode == 0, res.stdout + res.stderr
    ir = res.stdout
    # Extract the inner loop body of work_zip (inlined into main, the second loop after fill).
    target_ir = ir.split('fn f_work_zip_')[1].split('\nfn ')[0] if 'fn f_work_zip_' in ir else ir.split('fn f_main_')[1].split('\nfn ')[0]
    lines = target_ir.splitlines()
    zip_loop_lines = None
    for idx, line in enumerate(lines):
        if line.strip().startswith('loop '):
            indent = len(line) - len(line.lstrip())
            body = []
            for j in range(idx + 1, len(lines)):
                cur = lines[j]
                if len(cur) - len(cur.lstrip()) == indent and cur.strip().startswith('end '):
                    break
                body.append(cur)
            text = '\n'.join(body)
            if 'load ' in text and 'store ' not in text:
                zip_loop_lines = text
                break
    assert zip_loop_lines is not None, f'expected zip loop in IR:\n{target_ir}'
    assert 'ges ' not in zip_loop_lines, f'partner length check leaked into zip loop:\n{zip_loop_lines}'
    assert 'geu ' not in zip_loop_lines, f'bounds check leaked into zip loop:\n{zip_loop_lines}'
    assert 'brif ' in zip_loop_lines
