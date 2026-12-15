"""Regression tests for Batch 58 optimizations:
- Wave 1: Per-block parser `when` flag skipping `bk_block` pre-scan (blocks with/without
  `when`, nested `when`, and generic instantiation cloning via `node_clone_tree`)
- Wave 2: Compile-time `host_target_name`, in-run FS `exists` cache across imports, and
  in-run `embed()` deduplication across repeated and distinct embedded files
- Wave 3 & 4C: THP-slab compiler arena reserves, `scan_index` unit reserves, `intern`
  name table reserves, and `x_data_fix_push` fast path
- Wave 4B & 4B-2: Release `x64_emit` call-result fusion (`call`/`calli` -> `if_`/`brif`,
  `icmp` with zero/imm8/imm32/spill/callee-saved operands in both orders and signed/unsigned
  predicates, `mov` overwrite `x_call_skip_save`, direct-return `mask`/`eq`, direct-load
  stack parameters, and dead post-call restore elision before `ret`)
"""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build(compiler_bin, src_path, exe_path, *, release=False, extra_env=None):
    cmd = [compiler_bin, 'build', str(src_path), '-o', str(exe_path)]
    if release:
        cmd.append('--release')
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=patience(60))


def _build_and_run(compiler_bin, src_path, exe_path, *, release=False, extra_env=None):
    built = _build(compiler_bin, src_path, exe_path, release=release, extra_env=extra_env)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe_path)], env=dict(os.environ), capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return ran.stdout.strip()


CALL_FUSION_DEWY = r'''
$runtime_checks

let g_sink: int64 = 0

step = (x: int64):>int64 => {
    g_sink += 1
    (x * 7 + 3) xor (g_sink & 15)
}

pred_nz = (x: int64):>bool => {
    g_sink += 1
    (x & 3) not=? 0
}

ret_signed = (x: int64):>int64 => {
    g_sink += 1
    x - 500
}

ret_u64 = (x: uint64):>uint64 => {
    g_sink += 1
    x + uint64(10)
}

# 1. call -> if_ / brif with multiple live caller-saved locals across the call
test_call_branch_with_saves = (a: int64 b: int64 c: int64 d: int64):>int64 => {
    let t1 = a * 3 + 1
    let t2 = b * 5 + 2
    let t3 = c * 7 + 3
    let t4 = d * 11 + 4
    let acc: int64 = 0
    if pred_nz(t1 + t2) {
        acc += t1 + t2 + t3 + t4
    } else {
        acc += t1 - t2 + t3 - t4
    }
    if not pred_nz(t3 + t4) {
        acc += t2 * 2
    }
    acc + t1 + t2 + t3 + t4
}

# 2. call -> icmp with 0, imm8, imm32, callee-saved reg, spilled local, signed & unsigned, both orders
test_call_icmp_variants = (x: int64 y: int64):>int64 => {
    let s0 = x + 1
    let s1 = x + 2
    let s2 = x + 3
    let s3 = x + 4
    let s4 = x + 5
    let s5 = x + 6
    let s6 = x + 7
    let s7 = x + 8
    let s8 = y + 9
    let s9 = y + 10
    let acc: int64 = 0
    if ret_signed(x) <? 0 { acc += 1 }
    if ret_signed(x) <=? 0 { acc += 2 }
    if ret_signed(x) >? 0 { acc += 4 }
    if ret_signed(x) >=? 0 { acc += 8 }
    if ret_signed(x) =? 0 { acc += 16 }
    if ret_signed(x) not=? 0 { acc += 32 }
    if ret_signed(x) =? -17 { acc += 64 }
    if ret_signed(x) <? 100000 { acc += 128 }
    if 100000 >? ret_signed(x) { acc += 256 }
    if ret_signed(x) >? y { acc += 512 }
    if y <? ret_signed(x) { acc += 1024 }
    if ret_signed(x) <? s0 { acc += 2048 }
    if s8 <=? ret_signed(x) { acc += 4096 }
    if not (ret_signed(x) =? 5) { acc += 8192 }
    let b1: bool = ret_signed(x) =? -490
    let b2: bool = ret_signed(x) >=? s9
    if b1 { acc += 16384 }
    if b2 { acc += 32768 }
    let ux = uint64(x + 1000)
    let uy = uint64(y + 1000)
    if ret_u64(ux) <? uy { acc += 65536 }
    if uy <=? ret_u64(ux) { acc += 131072 }
    if ret_u64(ux) >? uint64(0) { acc += 262144 }
    acc + s0 + s1 + s2 + s3 + s4 + s5 + s6 + s7 + s8 + s9
}

# 3. Direct boolean returns from call+icmp, mask test, and comparison
direct_call_eq = (x: int64):>bool => ret_signed(x) =? 42
direct_call_lt = (x: int64 limit: int64):>bool => ret_signed(x) <? limit
direct_mask_nz = (flags: int64):>bool => (flags & 0x104) not=? 0
direct_mask_z = (flags: int64):>bool => (flags & 0x208) =? 0

# 4. Mutable variable overwritten immediately after call (x_call_skip_save) while other locals stay live
test_call_overwrite_live = (a: int64 b: int64 c: int64):>int64 => {
    let keep1 = a + 10
    let keep2 = b + 20
    let keep3 = c + 30
    let v = a * 2 + 1
    loop i in [0..5) {
        let prev = v
        v = step(v + i)
        if v <? 0 {
            v = -v
        }
        keep1 += (prev & 7)
    }
    v + keep1 + keep2 + keep3
}

# 5. Post-call dead-restore elision before ret & direct restore of saved caller-reg into RAX
ret_saved_after_call = (a: int64 b: int64 flag: bool):>int64 => {
    let p = a * 13 + 7
    let q = b * 17 + 11
    if flag {
        let _ = step(a)
        return p
    }
    let r = step(b)
    if r =? 0 {
        return step(p + q)
    }
    p + q + r
}

# 6. Indirect call (calli) fusion into branch and comparison
apply_branch = (f: ((int64):>int64) x: int64 limit: int64):>int64 => {
    let k1 = x + 3
    let k2 = limit + 5
    let out: int64 = 0
    if f(x) >? limit {
        out += k1 + k2
    } else {
        out += k1 - k2
    }
    if f(x + 1) not=? 0 {
        out += 100
    }
    out
}

# 7. Prologue direct-load of 7+ int and 9+ float stack parameters
many_params = (
    a0: int64 a1: int64 a2: int64 a3: int64 a4: int64 a5: int64 a6: int64 a7: int64
    f0: float64 f1: float64 f2: float64 f3: float64 f4: float64 f5: float64 f6: float64 f7: float64 f8: float64 f9: float64
):>int64 => {
    let s1 = step(a6 + a7)
    let isum = a0 + a1 * 2 + a2 * 3 + a3 * 4 + a4 * 5 + a5 * 6 + a6 * 7 + a7 * 8 + s1
    let fsum = f0 + f1 + f2 + f3 + f4 + f5 + f6 + f7 + f8 * 2.0 + f9 * 3.0
    isum + int64(fsum)
}

main = () => {
    printl(test_call_branch_with_saves(3 5 7 9))
    printl(test_call_branch_with_saves(4 6 8 10))
    printl(test_call_icmp_variants(10 5))
    printl(test_call_icmp_variants(500 0))
    printl(test_call_icmp_variants(600 200))
    printl(if direct_call_eq(542) { 1 } else { 0 })
    printl(if direct_call_eq(541) { 1 } else { 0 })
    printl(if direct_call_lt(400 0) { 1 } else { 0 })
    printl(if direct_call_lt(600 0) { 1 } else { 0 })
    printl(if direct_mask_nz(0x100) { 1 } else { 0 })
    printl(if direct_mask_nz(0x010) { 1 } else { 0 })
    printl(if direct_mask_z(0x010) { 1 } else { 0 })
    printl(if direct_mask_z(0x200) { 1 } else { 0 })
    printl(test_call_overwrite_live(7 11 13))
    printl(ret_saved_after_call(5 9 true))
    printl(ret_saved_after_call(5 9 false))
    printl(apply_branch(@ret_signed 600 50))
    printl(apply_branch(@ret_signed 400 50))
    printl(many_params(1 2 3 4 5 6 7 8 1.0 2.0 3.0 4.0 5.0 6.0 7.0 8.0 9.0 10.0))
    printl(g_sink)
}
'''


WHEN_CLONE_JO = r'''
plain_sum = (n: int) -> int:
    acc = 0
    loop i in [0..n):
        if (i & 1) == 0:
            acc += i * 3
        else:
            acc += i
    acc

generic_with_when[T] = (x: T) -> int:
    bonus = 1
    when TARGET == "linux":
        bonus += 10
        when TARGET != "windows":
            bonus += 100
        else:
            bonus += 200
    else:
        bonus += 5
    if true:
        inner = 0
        when TARGET == "linux":
            inner = 7
        else:
            inner = 3
        bonus += inner
    bonus + int(x)

main = ():
    print(plain_sum(10))
    print(generic_with_when(4))
    print(generic_with_when(i32(6)))
'''


def test_release_call_fusion_and_stack_params(compiler, tmp_path):  # noqa: F401
    src = tmp_path / 'call_fusion.dewy'
    src.write_text(CALL_FUSION_DEWY)
    out_dbg = _build_and_run(compiler, src, tmp_path / 'dbg', release=False)
    out_rel = _build_and_run(compiler, src, tmp_path / 'rel', release=True)
    out_noavx = _build_and_run(
        compiler, src, tmp_path / 'rel_noavx', release=True, extra_env={'DEWY_NO_AVX': '1'}
    )
    assert out_rel == out_dbg
    assert out_noavx == out_dbg
    lines = out_rel.splitlines()
    assert lines[5:13] == ['1', '0', '1', '0', '1', '0', '1', '0']


def test_when_flag_and_generic_clone(compiler, tmp_path):  # noqa: F401
    src = tmp_path / 'when_clone.jo'
    src.write_text(WHEN_CLONE_JO)
    out_dbg = _build_and_run(compiler, src, tmp_path / 'dbg', release=False)
    out_rel = _build_and_run(compiler, src, tmp_path / 'rel', release=True)
    assert out_rel == out_dbg
    assert out_dbg.splitlines() == ['85', '122', '124']


def test_embed_cache_and_import_exists_cache(compiler, tmp_path):  # noqa: F401
    (tmp_path / 'a.bin').write_bytes(b'ALPHA\x00\x01\xff12345')
    (tmp_path / 'b.bin').write_bytes(b'BETA-999')
    (tmp_path / 'helper.dewy').write_text(
        '$runtime_checks\n'
        'helper_a = ():>array<uint8> => $include_bytes(p"a.bin")\n'
        'helper_b = ():>array<uint8> => $include_bytes(p"b.bin")\n'
    )
    src = tmp_path / 'main.dewy'
    src.write_text(
        '$runtime_checks\n'
        'from p"helper.dewy" import (helper_a helper_b)\n'
        'main = () => {\n'
        '    let x1 = $include_bytes(p"a.bin")\n'
        '    let x2 = $include_bytes(p"a.bin")\n'
        '    let x3 = helper_a()\n'
        '    let y1 = $include_bytes(p"b.bin")\n'
        '    let y2 = helper_b()\n'
        '    printl(x1.length)\n'
        '    printl(if x1 =? x2 and x2 =? x3 { 1 } else { 0 })\n'
        '    printl(y1.length)\n'
        '    printl(if y1 =? y2 and x1 not=? y1 { 1 } else { 0 })\n'
        '}\n'
    )
    out_dbg = _build_and_run(compiler, src, tmp_path / 'dbg', release=False)
    out_rel = _build_and_run(compiler, src, tmp_path / 'rel', release=True)
    assert out_dbg == '13\n1\n8\n1'
    assert out_rel == out_dbg
