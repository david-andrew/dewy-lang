"""Soundness tests for release-mode extended unique-global analysis."""
import subprocess
from tests.support import compiler  # noqa: F401


def _run(compiler, tmp_path, src, ext, release):
    prog = tmp_path / (('rel' if release else 'dbg') + ext)
    out_bin = tmp_path / (('rel_bin' if release else 'dbg_bin') + ext.replace('.', '_'))
    prog.write_text(src)
    cmd = [compiler, 'build', str(prog), '-o', str(out_bin)]
    cmd.append('--release' if release else '--debug')
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    run = subprocess.run([str(out_bin)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr + run.stdout
    return run.stdout.strip()


def test_unique_globals_ext_soundness_dewy(compiler, tmp_path):
    src = r'''
$runtime_checks
let g_const:array<int64>=[10 20 30]
let g_param_ok:array<int64>=[1 2 3]
let g_param_copy:array<int64>=[11 12 13]
let g_loop_mut:array<int64>=[100 200 300]
let g_mixed_a:array<int64>=[21 22 23]
let g_saved:array<int64>=[]

bump_elem=(@x:int64):>void=>{x+=1}

write_via_param=(@a:array<int64> i:int64 v:int64):>void=>{
    a[i]=v
}

copy_via_param=(@a:array<int64>):>void=>{
    g_saved=a
}

main=():>void=>{
    # 1. Forced-fresh constant array global + @element + read-only loop
    let sum:int64=0
    loop x in g_const {sum+=x}
    g_const[0]=99
    bump_elem(@g_const[1])
    $runtime_assert sum =? 60
    $runtime_assert g_const[0] =? 99 and g_const[1] =? 21 and g_const[2] =? 30

    # 2. Safe @param + @elem
    write_via_param(@g_param_ok 1 43)
    bump_elem(@g_param_ok[2])
    $runtime_assert g_param_ok[0] =? 1 and g_param_ok[1] =? 43 and g_param_ok[2] =? 4

    # 3. Negative: callee copying @param must preserve COW
    copy_via_param(@g_param_copy)
    g_param_copy[0]=777
    $runtime_assert g_saved[0] =? 11 and g_param_copy[0] =? 777

    # 4. Negative: mutating global inside `loop x in g` must snapshot original elements
    let seen:int64=0
    loop x in g_loop_mut {
        seen+=x
        g_loop_mut[0]=0
        g_loop_mut[1]=0
        g_loop_mut[2]=0
    }
    $runtime_assert seen =? 600 and g_loop_mut[0] =? 0

    # 5. Negative: mixed callers of @param (unique global + shared local)
    write_via_param(@g_mixed_a 0 55)
    let loc:array<int64>=[1 2 3]
    let loc_keep=loc
    write_via_param(@loc 0 66)
    $runtime_assert g_mixed_a[0] =? 55 and loc_keep[0] =? 1 and loc[0] =? 66

    print("ok")
}
'''
    assert _run(compiler, tmp_path, src, '.dewy', release=True) == 'ok'
    assert _run(compiler, tmp_path, src, '.dewy', release=False) == 'ok'


def test_unique_globals_ext_soundness_ptr(compiler, tmp_path):
    src = r'''
g_ptr_ok: int[] = [1, 2, 3]
g_ptr_copy: int[] = [4, 5, 6]
g_ptr_assign: int[] = [7, 8, 9]
g_mixed_p: int[] = [31, 32, 33]

bump_elem = (x: mut int): x += 1
write_via_param = (a: mut int[], i: int, v: int): a[i] = v

main = ():
    # 1. Safe pointer to unique global + @p[0] + @p[0][i]
    p_ok = &g_ptr_ok
    p_ok[0][0] = 42
    write_via_param(p_ok[0], 1, 43)
    bump_elem(p_ok[0][2])
    assert(g_ptr_ok[0] == 42 and g_ptr_ok[1] == 43 and g_ptr_ok[2] == 4)

    # 2. Negative: value copy through ptr<array<T>> must preserve COW
    p_cp = &g_ptr_copy
    snap_cp = p_cp[0]
    g_ptr_copy[0] = 999
    assert(snap_cp[0] == 4 and g_ptr_copy[0] == 999)

    # 3. Negative: assigning shared array through ptr<array<T>> must preserve COW
    shared_src: int[] = [70, 80, 90]
    shared_keep = shared_src
    p_as = &g_ptr_assign
    p_as[0] = shared_src
    g_ptr_assign[0] = 888
    assert(shared_keep[0] == 70 and g_ptr_assign[0] == 888)

    # 4. Negative: mixed provenance of ptr<array<T>> (&global + &shared_local)
    p_g = &g_mixed_p
    p_g[0][0] = 77
    loc2: int[] = [5, 6, 7]
    loc2_keep = loc2
    p_l = &loc2
    p_l[0][0] = 88
    assert(g_mixed_p[0] == 77 and loc2_keep[0] == 5 and loc2[0] == 88)

    print("ok")
'''
    assert _run(compiler, tmp_path, src, '.jo', release=True) == 'ok'
    assert _run(compiler, tmp_path, src, '.jo', release=False) == 'ok'
