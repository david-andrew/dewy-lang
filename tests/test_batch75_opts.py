"""Focused regression tests for Batch 75 optimizations:
- 32-byte FactBound packing and 4-qword fact_hull / fact_hull_all + fact_set_bound dedup
  + inlined fact_capture fast path
- Direct register-preserving __free stubs (stub_addr[21] XMM+GPR, stub_addr[22] GPR-only)
  across ST and MT paths
- Re-patching incoming jumps (patch_here / patch_rel_here) past block-head nop_pad and
  recording imul/shift in x_pad_record
- Merged bl_eval_exact into bl_eval_dispatch, nf_decls reuse, and bounded @noinline
  follow-up inlining in release_pipeline
"""
import os
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout, check_determinism=False):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout

    if check_determinism:
        rel_1w = tmp_path / f'{name}_rel_1w'
        rel_4w = tmp_path / f'{name}_rel_4w'
        for binary, workers in [(rel_1w, '1'), (rel_4w, '4')]:
            env = {**os.environ, 'DEWY_EMIT_WORKERS': workers}
            built = subprocess.run(
                [compiler, 'build', src, '-o', binary, '--release'],
                capture_output=True, text=True, timeout=patience(60), env=env,
            )
            assert built.returncode == 0, built.stdout + built.stderr
        assert rel_1w.read_bytes() == rel_4w.read_bytes(), f'{name}: 1w != 4w release output'


def test_fact_bound_32b_hull_and_capture(compiler, tmp_path):  # noqa: F811
    # Proven code: joins with nz, wide (loop-widened), and interval bounds must keep valid proofs.
    code = '''
prove_join = (xs:array<int64> flag:bool k:int64):>int64 => {
    if xs.length <? 4 or xs.length >? 100 { return 0 }
    if k <? -1000 or k >? 1000 { return 0 }
    let idx:int64 = if flag { 1 } else { 2 }
    let d:int64 = if flag { 3 } else { -5 }
    # Both arms nonzero -> hull preserves nz, division is statically proven.
    let q:int64 = k // d
    # Both arms in [1, 2] < xs.length -> index is statically proven.
    let a:int64 = xs[idx]
    # Loop widens i within [0, xs.length); join with entry keeps [0, xs.length - 1].
    let acc:int64 = int64<overflow='wrap'>(a + q)
    let i:int64 = 0
    loop i <? xs.length {
        let step:int64 = if (i & 1) =? 0 { xs[i] } else { int64<overflow='wrap'>(xs[i] + 1) }
        acc = int64<overflow='wrap'>(acc + step)
        i += 1
    }
    acc
}

main = ():>void => {
    let xs:array<int64> = [10 20 30 40 50]
    let r1 = prove_join(xs true 30)
    let r2 = prove_join(xs false 30)
    print("{r1} {r2}")
}
'''
    _build_and_compare(compiler, tmp_path, 'fact_bound_hull', code, '182 176')

    # Negative check: joining 0 with 3 must NOT falsely preserve nz.
    bad_src = tmp_path / 'fact_bound_bad_nz.dewy'
    bad_src.write_text('''
bad_div = (flag:bool k:int64):>int64 => {
    let d:int64 = if flag { 0 } else { 3 }
    k // d
}
main = ():>void => {
    print("{bad_div(false 9)}")
}
''')
    res = subprocess.run(
        [compiler, 'check', bad_src],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert res.returncode != 0, 'Expected division-by-zero proof failure when nz is not preserved'


def test_direct_free_stubs_preserve_xmm_gpr_and_mt(compiler, tmp_path):  # noqa: F811
    code = '''
# Exercises stub_addr[21] (XMM + GPR live across heap frees) and stub_addr[22] (GPR-only).
free_with_floats = (n:int64):>float64 => {
    $runtime_checks
    let f0:float64 = 1.25
    let f1:float64 = 2.5
    let f2:float64 = 3.75
    let f3:float64 = 0.5
    let g0:int64 = 7
    let g1:int64 = 11
    let acc:float64 = 0.0
    loop i in [0..n) {
        let tmp:array<int64> = [i i + 1 i + 2 i + 3 i + 4 i + 5]
        let s:int64 = tmp[0] + tmp[5] + g0 + g1
        acc += float64(s) * f3 + f0 + f1 - f2
        # tmp is dropped here via CALL_RC_DEC -> direct __free stub while f0..f3, g0..g1 are live
        g0 = (g0 * 3 + 1) & 255
        g1 = (g1 * 5 + 3) & 255
    }
    acc + f0 + f1 + f2 + float64(g0 + g1)
}

free_gpr_only = (n:int64):>int64 => {
    $runtime_checks
    let a:int64 = 13
    let b:int64 = 29
    let c:int64 = 47
    let total:int64 = 0
    loop i in [0..n) {
        let buf:array<int64> = [i a b c]
        total += buf[0] + buf[1] + buf[2] + buf[3]
        a = (a + 7) & 511
        b = (b + 11) & 511
        c = (c + 13) & 511
    }
    total + a + b + c
}

main = ():>void => {
    $runtime_checks
    let r_fp = free_with_floats(80)
    let r_gpr = free_gpr_only(80)
    let mt_sum = atomic(0)
    concurrent {
        spawn {
            let s:int64 = free_gpr_only(40)
            mt_sum.add(s)
        }
        spawn {
            let s:int64 = free_gpr_only(40)
            mt_sum.add(s)
        }
    }
    print("{int64(r_fp)} {r_gpr} {mt_sum.load}")
}
'''
    _build_and_compare(compiler, tmp_path, 'direct_free_stubs', code, '12633 61657 54578', check_determinism=True)


def test_nop_pad_repatch_and_imul_shift_padding(compiler, tmp_path):  # noqa: F811
    # Tight loops, diamond merges into compare-branches, match jump tables, and imul/shift
    # instructions near branch boundaries to exercise patch_here / patch_rel_here re-patching
    # and x_pad_record on imul/shift.
    code = '''
dispatch_loop = (n:int64):>int64 => {
    $runtime_checks
    let acc:int64 = 17
    loop i in [0..n) {
        let tag:int64 = i & 7
        let v:int64 = match tag {
            <0> => {
                let x = i * 3 + 1
                if x >? 20 { x << 2 } else { x * 5 }
            }
            <1> => {
                let y = i * 7 - 3
                if (y & 3) =? 0 { y >> 1 } else { y * 9 }
            }
            <2> => {
                let z = (i << 3) + 5
                if z >? 100 { z - 17 } else { z + 11 }
            }
            <3> => {
                let w = i * 11 + 2
                if w <? 50 { w << 1 } else { w >> 2 }
            }
            <4> => {
                let u = (i * 13) xor 0x55
                if (u & 1) =? 0 { u + 3 } else { u - 7 }
            }
            <5> => {
                let t = i * 17
                if t >? 200 { t >> 3 } else { t * 2 }
            }
            <6> => (i << 4) - i * 3
            <7> => (i * 19 + 1) >> 1
            _ => 0
        }
        # Diamond merge right into a compare-branch with imul/shift
        let adj:int64 = if (v & 1) =? 0 { v * 3 } else { v << 1 }
        if adj >? 500 {
            acc = (acc + (adj >> 2)) xor (i * 5)
        } else {
            acc = (acc + adj + 1) xor (i << 2)
        }
    }
    acc
}

main = ():>void => {
    print("{dispatch_loop(128)}")
}
'''
    _build_and_compare(compiler, tmp_path, 'nop_pad_repatch', code, '53262', check_determinism=True)


def test_bl_eval_exact_and_noinline_followup_inline(compiler, tmp_path):  # noqa: F811
    # 1. Verify @noinline follow-up inline pass in release_pipeline (.jo supports @noinline)
    jo_src = tmp_path / 'noinline_followup.jo'
    jo_src.write_text('''@noinline
cold_tail = (x: int) -> int:
    x * 7 + 13

inner_work = (x: int, flag: bool) -> int:
    if x < 0: return cold_tail(-x)
    if x > 100000: return cold_tail(x - 100000)
    a = x * 3 + 5
    b = a xor (x << 1)
    c = b + 19
    if flag: c + x * 11
    else: c - x

wrap_false = (x: int) -> int:
    inner_work(x, false)

@noinline
outer_noinline = (n: int) -> int:
    r = wrap_false(n)
    if r < 0: -r
    else: r + 1

main = () -> int:
    s = 0
    loop i in [0..20):
        s += outer_noinline(i)
    print(s)
    0
''')
    for flags in [[], ['--release']]:
        out_bin = tmp_path / ('noinline_rel' if flags else 'noinline_def')
        built = subprocess.run(
            [compiler, 'build', jo_src, '-o', out_bin, *flags],
            capture_output=True, text=True, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
        run = subprocess.run([out_bin], capture_output=True, text=True, timeout=patience(15))
        assert run.returncode == 0, run.stderr
        assert run.stdout.strip() == '816'

    # 2. Verify merged bl_eval_dispatch exact gate, nf_decls default-arg path, and __arr_new_raw
    #    (which inlines __alloc_z with zero=false folded away via the @noinline follow-up pass)
    code = '''
add_opt = (a:int b:int=10):>int => {
    a + b
}

Triple:type=[a:int64 b:int64 c:int64]

main = ():>void => {
    let e1 = add_opt(5) + add_opt(5 20)
    let b1:array<uint8> = fill(uint8(7) 32)
    let b4:array<int32> = fill(int32(9) 16)
    let b8:array<int64> = fill(int64(11) 12)
    let b24:array<Triple> = fill(Triple[1 2 3] 8)
    let arr_sum:int64 = int64(b1[31]) + int64(b4[15]) + b8[11] + b24[7].a + b24[7].b + b24[7].c
    print("{e1} {arr_sum}")
}
'''
    _build_and_compare(compiler, tmp_path, 'bl_exact_arr_raw', code, '40 33', check_determinism=True)
