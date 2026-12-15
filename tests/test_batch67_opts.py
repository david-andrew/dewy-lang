"""Focused regression tests for Batch 67 optimizations:
- Open-row write/panic effects and O(1) local interval prover (Wave 1)
- exact_count_bound fast path and lexer indentation diagnostics (Wave 2)
- Single-pass while-loop try-commit, nested/runtime-checked/proven-assert rollback (Waves 3 & 4)
- x64_baseline fnref aux=3, Linux cabi, proven-word shifts, math refinements,
  192-bit exact ops, and 128-bit exact division/modulo (Wave 5)
"""
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare_default_vs_release(compiler, tmp_path, name, code, expected_stdout):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run([compiler, 'build', src, '-o', binary, *flags],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(10))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(10))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout


def _expect_trap(compiler, tmp_path, name, code, needle):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    built = subprocess.run([compiler, 'build', src, '-o', def_bin],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    r = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(10))
    assert r.returncode != 0, f'expected trap, got stdout={r.stdout!r}'
    combined = r.stdout + r.stderr
    assert needle in combined, f'expected {needle!r} in {combined!r}'


def test_while_try_commit_nested_runtime_assert_and_cursor(compiler, tmp_path):  # noqa: F811
    code = '''
scan_pairs=(xs:array<int64>):>int64=>{
    let total:int64=0
    let i:int64=0
    loop i <? xs.length {
        $runtime_assert i >=? 0
        let j:int64=i
        let inner:int64=0
        loop j <? xs.length {
            inner += xs[j]
            j += 1
        }
        total += inner
        i += 1
    }
    total
}

rt_loop=(xs:array<int64> limit:int64):>int64=>{
    $runtime_checks
    let i:int64=0
    let acc:int64=0
    loop i <? limit {
        acc += xs[i]
        i += 1
    }
    acc
}

zero_int_loop=(flag:bool):>string=>{
    let active=flag
    let out="init"
    loop active {
        out="done"
        active=false
    }
    out
}

main=():>void=>{
    let xs:array<int64>=[1 2 3 4]
    printl"{scan_pairs(xs)}|{rt_loop(xs 3)}|{zero_int_loop(true)}|{zero_int_loop(false)}"
}
'''
    _build_and_compare_default_vs_release(compiler, tmp_path, 'b67_while', code, '30|6|done|init')


def test_while_try_commit_nested_preserves_outer_abort_and_for_while(compiler, tmp_path):  # noqa: F811
    code = '''
unpack_then_inner_while=(rows:array<array<int64>>):>int=>{
    let total:int=0
    let r:int64=0
    loop r <? rows.length {
        let fields=rows[r]
        if fields.length >=? 3 {
            let [a b c]=[fields[0] fields[1] fields[2]]
            let k:int64=0
            loop k <? 2 {
                total += a + b + c + k
                k += 1
            }
        }
        r += 1
    }
    total
}

while_for_while=(xs:array<int64>):>int=>{
    let total:int=0
    let i:int64=0
    loop i <? xs.length {
        loop j in [0..2) {
            let k:int64=0
            loop k <=? j {
                total += xs[i] + k
                k += 1
            }
        }
        if xs.length >=? 3 {
            let [a b c]=[xs[0] xs[1] xs[2]]
            total += a + b + c
        }
        i += 1
    }
    total
}

main=():>void=>{
    let rows:array<array<int64>>=[[1 2 3] [4 5 6]]
    printl"{unpack_then_inner_while(rows)}|{while_for_while([1 2 3])}"
}
'''
    _build_and_compare_default_vs_release(compiler, tmp_path, 'b67_nested_abort', code, '44|39')


def test_while_try_commit_rollback_preserves_compile_error(compiler, tmp_path):  # noqa: F811
    src = tmp_path / 'b67_while_err.dewy'
    src.write_text('''
bad_loop=(xs:array<int64> n:int64):>int64=>{
    let i:int64=0
    let sum:int64=0
    loop i <? n {
        sum += xs[i]
        i += 1
    }
    sum
}
main=():>void=>{printl"{bad_loop([1 2 3] 4)}"}
''')
    r = subprocess.run([compiler, 'build', src, '-o', tmp_path / 'b67_while_err_bin'],
                       capture_output=True, text=True, timeout=patience(60))
    assert r.returncode != 0
    assert 'xs[i]' in (r.stdout + r.stderr) or 'bounds' in (r.stdout + r.stderr) or 'range' in (r.stdout + r.stderr)


def test_local_interval_narrow_exact_and_open_row_effects(compiler, tmp_path):  # noqa: F811
    code = '''
narrow_sum=(a:int64<0 <=? a and a <=? 1000> b:int64<0 <=? b and b <=? 1000>):>int16=>{
    a + b
}

open_write_caller=(@xs:array<int64> f:((@a:array<int64>):>void)):>int64=>{
    f(@xs)
    xs.length
}

add_one=(@xs:array<int64>):>void=>{
    xs.push(42)
}

main=():>void=>{
    let xs:array<int64>=[1 2]
    let n=open_write_caller(@xs @add_one)
    $runtime_assert xs.length >? 2
    printl"{narrow_sum(123 456)}|{n}|{xs[2]}"
}
'''
    _build_and_compare_default_vs_release(compiler, tmp_path, 'b67_interval_eff', code, '579|3|42')


def test_x64_baseline_fnref_table_shifts_and_math_refinement(compiler, tmp_path):  # noqa: F811
    code = '''
State:type=[acc:int64]
Handler:type=((@s:State x:int64):>int64)
Entry:type=[tag:string run:Handler]

h_add=(@s:State x:int64):>int64=>{$runtime_checks s.acc += x; s.acc}
h_mul=(@s:State x:int64):>int64=>{$runtime_checks s.acc *= x; s.acc}

make_table=():>array<Entry>=>[
    Entry["add" @h_add]
    Entry["mul" @h_mul]
]

shift_word=(k:int64<0 <=? k and k <? 63>):>int=>{
    1 << k
}

shift_right=(v:int64<0 <=? v and v <=? 1000000> k:int64<0 <=? k and k <? 70>):>int=>{
    let m:int=v
    m >> k
}

PosInt:type=int<(>? 0)>
check_pos=(x:int):>PosInt=>{
    $runtime_checks
    x
}

main=():>void=>{
    let st=State[5]
    let tbl=make_table
    $runtime_assert tbl.length >=? 2
    let a=tbl[0].run(@st 7)
    let b=tbl[1].run(@st 3)
    let p62=shift_word(62)
    let p10=shift_word(10)
    let sr1=shift_right(1024 3)
    let sr2=shift_right(1024 68)
    let pos=check_pos(p62)
    printl"{a}|{b}|{p10}|{p62}|{sr1}|{sr2}|{pos =? p62}"
}
'''
    _build_and_compare_default_vs_release(
        compiler, tmp_path, 'b67_fnref_shift_ref', code,
        '12|36|1024|4611686018427387904|128|0|true',
    )


def test_x64_baseline_math_refinement_traps(compiler, tmp_path):  # noqa: F811
    code = '''
PosInt:type=int<(>? 0)>
check_pos=(x:int):>PosInt=>{
    $runtime_checks
    x
}
main=():>void=>{
    let z:int=0
    let p=check_pos(z)
    printl"{p}"
}
'''
    _expect_trap(compiler, tmp_path, 'b67_math_ref_trap', code, 'refinement failed')


def test_x64_baseline_exact_192_and_div128(compiler, tmp_path):  # noqa: F811
    code = '''
# 192-bit comparison (u64*u64 > (u64<<32)|u64) and checked store (u64*u64 + u64 + u64)
cmp_wide=(a:uint64 b:uint64 r:uint64 lo:uint64):>bool=>{
    a * b >? ((r << 32) or lo)
}

mul_acc=(a:uint64 b:uint64 c:uint64 d:uint64):>uint64=>{
    $runtime_checks
    a * b + c + d
}

# 128-bit exact unsigned fast path (including divisor >= 2^63)
mod_128=(hi:uint64 lo:uint64 d:uint64<d >? 0>):>uint64=>{
    $runtime_checks
    ((hi << 32) or lo) % d
}

div_128_u=(hi:uint64 lo:uint64 d:uint64<d >? 0>):>uint64=>{
    $runtime_checks
    ((hi << 64) or lo) // d
}

# 128-bit signed restoring loop with Dewy floor division/modulo & INT64_MIN // -1
floor_div_128=(a:int64 b:int64 c:int64<(not=? 0)>):>int=>{
    (a + b) // c
}

floor_mod_128=(a:int64 b:int64 c:int64<(not=? 0)>):>int=>{
    (a + b) % c
}

main=():>void=>{
    let c1=cmp_wide(uint64(0x100000000) uint64(0x100000000) uint64(0xFFFFFFFF) uint64(0xFFFFFFFF))
    let c2=cmp_wide(uint64(10) uint64(20) uint64(0) uint64(200))
    let m1=mul_acc(uint64(1000000) uint64(2000000) uint64(3000) uint64(45))
    let r1=mod_128(uint64(0x12345678) uint64(0x9ABCDEF0) uint64(97))
    let big_d:uint64=uint64(1) << 63
    let q1=div_128_u(uint64(3) uint64(7) big_d)
    let r2=mod_128(uint64(0xFFFFFFFF) uint64(0xFFFFFFFF) big_d)
    let fd1=floor_div_128(-9223372036854775807 -1 -1)
    let fd2=floor_div_128(-5000000000000000000 -5000000000000000000 3)
    let fm2=floor_mod_128(-5000000000000000000 -5000000000000000000 3)
    let fd3=floor_div_128(5000000000000000000 5000000000000000000 -3)
    let fm3=floor_mod_128(5000000000000000000 5000000000000000000 -3)
    printl"{c1}|{c2}|{m1}|{r1}|{q1}|{r2}|{fd1}|{fd2}|{fm2}|{fd3}|{fm3}"
}
'''
    _build_and_compare_default_vs_release(
        compiler, tmp_path, 'b67_exact192_div128', code,
        'true|false|2000000003045|26|6|9223372036854775807|9223372036854775808|-3333333333333333334|2|-3333333333333333334|-2',
    )


def test_x64_baseline_exact_192_overflow_traps(compiler, tmp_path):  # noqa: F811
    code = '''
mul_acc=(a:uint64 b:uint64 c:uint64 d:uint64):>uint64=>{
    $runtime_checks
    a * b + c + d
}
main=():>void=>{
    let x=mul_acc(uint64(0x100000000) uint64(0x100000000) uint64(1) uint64(1))
    printl"{x}"
}
'''
    _expect_trap(compiler, tmp_path, 'b67_exact192_ovf', code, 'overflow')


def test_x64_baseline_div128_zero_traps(compiler, tmp_path):  # noqa: F811
    code = '''
floor_div_128=(a:int64 b:int64 c:int64):>int=>{
    $runtime_checks
    (a + b) // c
}
main=():>void=>{
    let z:int64=0
    printl"{floor_div_128(5000000000000000000 5000000000000000000 z)}"
}
'''
    _expect_trap(compiler, tmp_path, 'b67_div128_zero', code, 'zero')

