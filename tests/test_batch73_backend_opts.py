"""Batch 73 regression tests: SU_VAR global assignment lookup, release RDX allocation,
shrink-wrap prefix remapping, and SysV call-argument register preference."""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler, tmp_path, name, source, *, release=True):
    prog = tmp_path / f'{name}.dewy'
    prog.write_text(source, encoding='utf-8')
    out_bin = tmp_path / name
    cmd = [compiler, 'build', str(prog), '-o', str(out_bin)]
    if release:
        cmd.append('--release')
    env = dict(os.environ, DEWY_NO_AUDIO='1')
    res = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=patience(60))
    assert res.returncode == 0, res.stdout + res.stderr
    run_res = subprocess.run([str(out_bin)], capture_output=True, text=True, env=env, timeout=patience(30))
    assert run_res.returncode == 0, run_res.stdout + run_res.stderr
    return run_res.stdout.strip()


@pytest.mark.core_quick
def test_su_var_global_assignment_and_shadowing(compiler, tmp_path):
    """Module global assignment via SU_VAR works alongside local shadowing."""
    src = """\
$runtime_checks

let g_count:int64=10
let g_acc:int64=1

bump=(delta:int64):>void=>{
    g_count = g_count + delta
    g_acc = g_acc * 2 + delta
}

shadow_local=(x:int64):>int64=>{
    let g_count:int64=x + 5
    g_count = g_count + 1
    g_count
}

bump(3)
bump(4)
let local_val=shadow_local(100)
printl("{g_count}")
printl("{g_acc}")
printl("{local_val}")
"""
    out_dbg = _build_and_run(compiler, tmp_path, 'su_var_dbg', src, release=False)
    out_rel = _build_and_run(compiler, tmp_path, 'su_var_rel', src, release=True)
    assert out_dbg.splitlines() == ['17', '14', '106']
    assert out_rel == out_dbg


@pytest.mark.core_quick
def test_release_rdx_div_mod_select_index_spill_and_bitmask(compiler, tmp_path):
    """Exercise release-mode allocatable RDX across divs/rems, M_INDEX spills,
    fused/unfused select, zero/copy, bitmask branches, and shl+add."""
    src = """\
$runtime_checks

let g_arr:array<int64>=[3 7 11 13 17 19 23 29 31 37 41 43 47 53 59 61]

SmallPair:type=[a:int64 b:int64]
BigBlock:type=[v0:int64 v1:int64 v2:int64 v3:int64 v4:int64 v5:int64 v6:int64 v7:int64 v8:int64 v9:int64]

stress_rdx=(a:int64 b:int64 c:int64 d:int64 e:int64 f:int64 xs:array<int64>):>int64=>{
    let p0=a + c * 3
    let p1=b + c * 5
    let p2=d + c * 7
    let p3=e + c * 11
    let p4=f + c * 13
    let p5=p0 xor p1
    let p6=p2 xor p3
    let p7=p4 xor p5
    let p8=p6 + p7
    let p9=p0 + p2 + p4
    let p10=p1 + p3 + p5
    let p11=p6 + p8 + p9
    let p12=p7 + p10 + p11

    let denom=if c =? 0 {1} else {c}
    let q=(p0 + p11 + 1000) // denom
    let r=(p1 + p12 + 1000) % denom

    let tag:int64=match c {
        <2 | 5 | 7 | 11 | 13> => 100
        <3 | 4 | 6 | 8 | 9> => 200
        _ => 300
    }

    let idx0=c & 7
    let idx1=(c + 3) & 7
    let gx=g_arr[idx0] + g_arr[idx1]
    let xl=if idx0 <? xs.length and idx1 <? xs.length {xs[idx0] + xs[idx1]} else {0}

    let cond_val=(p8 xor p9) & 1
    let s1=if cond_val not=? 0 {p10} else {p12}
    let s2=if p2 >? p3 {p4} else {p5}

    let sp=SmallPair[a=p0 + q b=p1 + r]
    let sp2=sp
    let bb=BigBlock[v0=0 v1=0 v2=0 v3=0 v4=0 v5=0 v6=0 v7=0 v8=0 v9=0]

    let u32a:uint32=uint32(a & 15) + uint32(1)
    let u32b:uint32=uint32(b & 15) + uint32(2)
    let u32p:uint32=u32a * u32b
    let u64p:uint64=uint64(d & 15) * uint64(e & 15)

    p0 + p1 + p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9 + p10 + p11 + p12 + q + r + tag + gx + xl + s1 + s2 + sp2.a + sp2.b + bb.v0 + bb.v9 + int64(u32p) + int64(u64p)
}

let xs:array<int64>=[10 20 30 40 50 60 70 80]
let total:int64=0
loop i in [1..12) {
    total = total + stress_rdx(i i * 2 i i + 3 i + 5 i + 7 xs)
}
printl("{total}")
"""
    out_dbg = _build_and_run(compiler, tmp_path, 'rdx_dbg', src, release=False)
    out_rel = _build_and_run(compiler, tmp_path, 'rdx_rel', src, release=True)
    assert out_rel == out_dbg


@pytest.mark.core_quick
def test_release_shrink_wrap_prefix_remap_and_call_arg_pref(compiler, tmp_path):
    """Exercise shrink-wrap remapping of callee-saved/spilled prefix locals
    across early returns and tail calls, plus call/calli argument preferences."""
    src = """\
$runtime_checks

let g_data:array<int64>=[0 5 10 15 20 25 30 35]
let g_pos:int64=0

sink6=(a:int64 b:int64 c:int64 d:int64 e:int64 f:int64):>int64=>{
    a * 1 + b * 2 + c * 3 + d * 5 + e * 7 + f * 11
}

slow_helper=(x:int64 y:int64 z:int64):>int64=>{
    sink6(x + 1 y + 2 z + 3 x xor y y xor z x + y + z)
}

sw_zero_param=():>int64=>{
    let p=g_pos
    let n=g_data.length
    let v=if p <? n {g_data[p]} else {-1}
    if v =? 0 {
        g_pos = p + 1
        return 77
    }
    let r1=slow_helper(p n v)
    let r2=slow_helper(v p + 1 n - 1)
    r1 + r2 + p + n + v
}

sw_two_param=(a:int64 b:int64):>int64=>{
    let x=a + 17
    let y=b + 29
    let z=x xor y
    if a <? 0 {
        return sink6(x y z a b 9)
    }
    let r1=slow_helper(x y z)
    let r2=slow_helper(z x y)
    r1 + r2 + x + y + z + a + b
}

apply_indirect=(fn_cb:<(int64 int64 int64):>int64> xs:array<int64> i:int64):>int64=>{
    let a=if i <? xs.length {xs[i]} else {0}
    let b=a + 7
    let c=if i + 1 <? xs.length {xs[i + 1]} else {1}
    fn_cb(a b c)
}

g_pos = 0
let a=sw_zero_param
let b=sw_zero_param
let c=sw_two_param(-3 4)
let d=sw_two_param(5 6)
let e=apply_indirect(@slow_helper g_data 2)
printl("{a}")
printl("{b}")
printl("{c}")
printl("{d}")
printl("{e}")
"""
    out_dbg = _build_and_run(compiler, tmp_path, 'sw_dbg', src, release=False)
    out_rel = _build_and_run(compiler, tmp_path, 'sw_rel', src, release=True)
    assert out_rel == out_dbg
