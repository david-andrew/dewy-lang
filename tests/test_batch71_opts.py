"""Focused regression tests for Batch 71 optimizations:
- Waves 1-5: facts lifecycle, prelude demand, baseline line table, exact binary,
  node_set_list_1/2, frame-free fast paths
- Wave 6: release shrink-wrapping with tail calls, M_INDEX, select, split RCX/RDX
- Wave 7: FnInst hot field packing, fn_pack_any, call int_lit/str_lit fast paths
- Wave 8: OS-zeroed AST node arena with zero-on-truncate
- Wave 9: lower_uniqueness $unsafe intrinsics, assume(A_RC1) after setlen/truncate/
  insert/extend/fill, opt_rewrite select-empty/add non-null folding, lex() cache skip
- Wave 10: FactState s+@s COW elimination, dir_defer_silent / dir_sites gating,
  cached lib_dir surface paths, cap-based reuse in choose_from_types & map_args
- Wave 11: pooled uu_mk_union worklist, exponential exact resizes, pre-reserved tables
- Wave 12: Jo arr.data() select lowering & deref elimination, non-constant comparison
  non-null deduction (including negative-index edge cases), 8-byte slot store forwarding
"""
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout, ext='dewy'):
    src = tmp_path / f'{name}.{ext}'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run([compiler, 'build', src, '-o', binary, *flags],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout


def test_shrink_wrap_uniqueness_and_nonnull_folding(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks

# Tail-call + select + indexed memory access + split RCX/RDX for release shrink-wrapping.
leaf_idx=(xs:array<int64> i:int64 k:int64):>int64=>$unsafe {
    let p=xs.ptr
    let v=p[i]
    let sel=if k >? 0 {v + k} else {v - k}
    sel + (k << 1)
}

tail_dispatch=(xs:array<int64> i:int64 k:int64):>int64=>{
    if i <? 0 or i >=? xs.length {return -1}
    leaf_idx(xs i k)
}

# Uniqueness & A_RC1 after setlen/truncate/insert/extend/fill + COW aliasing safety.
test_cow_and_unsafe=():>string=>$unsafe {
    let a:array<int64>=fill(int64(7) 4)
    let alias_a=a
    a.insert(99 1)
    a.extend([100 101])
    a.truncate(5)
    let b:array<int64>=[]
    b.reserve(8)
    __set_len(b 3)
    let bp=b.ptr
    bp[0]=11
    bp[1]=22
    bp[2]=33
    let alias_b=b
    let c:array<int64>=[]
    c.reserve(4)
    __set_len(c 3)
    mem_copy(c.ptr as ptr<uint8> b.ptr as ptr<uint8> 24)
    # Dewy arr.ptr is never null, even on empty arrays (select-empty non-null folding).
    let empty:array<int64>=[]
    let pnull=uint64(0) as ptr<int64>
    let nonnull_empty=if empty.ptr not=? pnull {1} else {0}
    let nonnull_nonempty=if b.ptr not=? pnull and (b.ptr + 1) not=? pnull {1} else {0}
    # Modifying b after aliasing must not corrupt alias_b.
    b[0]=777
    "{a.length}:{a[1]}:{alias_a.length}:{alias_a[1]}:{alias_b[0]}:{b[0]}:{c[2]}:{nonnull_empty}:{nonnull_nonempty}"
}

main=():>void=>{
    let xs:array<int64>=[10 20 30 40]
    let t1=tail_dispatch(xs 2 5)
    let t2=tail_dispatch(xs 1 (-3))
    let t3=tail_dispatch(xs 9 1)
    let cow=test_cow_and_unsafe()
    printl"{t1}|{t2}|{t3}|{cow}"
}
'''
    _build_and_compare(
        compiler, tmp_path, 'b71_sw_uq', code,
        '45|17|-1|5:99:4:7:11:777:33:1:1',
    )


def test_unions_overloads_map_args_and_facts(compiler, tmp_path):  # noqa: F811
    code = '''
# Nested unions + optionals to exercise pooled uu_mk_union worklist.
LeafA:type=[a:int64]
LeafB:type=[b:int64]
LeafC:type=[c:string]
SubU:type=LeafA | LeafB
BigU:type=SubU? | LeafC | none

tag_val=(u:BigU):>int64=>{
    $runtime_checks
    if u is? LeafA {return u.a}
    if u is? LeafB {return u.b * 10}
    if u is? LeafC {return u.c.length}
    -1
}

# Overloaded functions with int/str literals, defaults, and >8 parameters (choose_from_types & map_args).
sum10=(a:int64 b:int64 c:int64 d:int64 e:int64 f:int64 g:int64 h:int64 i:int64 j:int64=10):>int64=>{
    $runtime_checks
    a + b + c + d + e + f + g + h + i + j
}
pick=(x:int64):>int64=>{
    $runtime_checks
    x + 1
}
pick=(x:uint64):>int64=>999
pick=(s:string):>int64=>{
    $runtime_checks
    s.length + 100
}
pick=(x:int64 y:int64):>int64=>{
    $runtime_checks
    x * 10 + y
}

# Facts summaries, array loops, and if-expressions returning scalars (FactState ref queries).
bounded_index=(xs:array<int64> flag:bool):>int64=>{
    $runtime_checks
    if xs.length <? 3 {return 0}
    let idx=if flag {1} else {2}
    let total:int64=0
    loop i in 0.. and x in xs {
        total += x + xs[i]
    }
    total + xs[idx]
}

# Non-constant comparison edge cases: i < arr.length with negative i on empty array
# must NOT assume arr != null (only non-negative i implies arr != null).
neg_cmp_empty=(xs:array<int64> i:int64):>int64=>{
    if i <? xs.length {
        if i >=? 0 {return xs[i]}
        return -99
    }
    -1
}

pos_cmp_nonempty=(xs:array<int64> i:int64):>int64=>{
    $runtime_checks
    if i >=? 0 and i <? xs.length {
        return xs[i] + xs.length
    }
    0
}

main=():>void=>{
    $runtime_checks
    let u1:BigU=LeafA(4)
    let u2:BigU=LeafB(3)
    let u3:BigU=LeafC("abcd")
    let u4:BigU=none
    let uv=tag_val(u1) + tag_val(u2) + tag_val(u3) + tag_val(u4)
    let s10=sum10(1 2 3 4 5 6 7 8 9) + sum10(1 2 3 4 5 6 7 8 9 j=20)
    let pk=pick(5) + pick("hi") + pick(3 7)
    let xs:array<int64>=[2 4 6]
    let bi=bounded_index(xs true) + bounded_index(xs false)
    let empty:array<int64>=[]
    let ne1=neg_cmp_empty(empty (-1))
    let ne2=neg_cmp_empty(empty 0)
    let pe1=pos_cmp_nonempty(xs 1)
    let pe2=pos_cmp_nonempty(empty 0)
    printl"{uv}|{s10}|{pk}|{bi}|{ne1}|{ne2}|{pe1}|{pe2}"
}
'''
    _build_and_compare(
        compiler, tmp_path, 'b71_union_facts', code,
        '37|120|145|58|-99|-1|7|0',
    )


def test_jo_arr_data_null_and_deref(compiler, tmp_path):  # noqa: F811
    code = '''
check_empty = (xs: int[]) -> int:
    p = xs.data()
    if p == null:
        return 11
    return 22

sum_direct = (xs: int[]) -> int:
    p = xs.data()
    if xs.len() == 0:
        return 0
    s = 0
    i = 0
    loop i < xs.len():
        s += p[i]
        i += 1
    return s

first_uncond = (xs: int[]) -> int:
    p = xs.data()
    return p[0] + xs.len()

main = ():
    empty: int[] = []
    full = [10, 20, 30]
    print("{check_empty(empty)}|{check_empty(full)}|{sum_direct(empty)}|{sum_direct(full)}|{first_uncond(full)}")
'''
    _build_and_compare(
        compiler, tmp_path, 'b71_jo_data', code,
        '11|22|0|60|13', ext='jo',
    )


def test_dir_defer_preserves_static_panic_reason_and_obligations(compiler, tmp_path):  # noqa: F811
    # A static no-traps caller calling a $runtime_checks callee must still report the panic reason.
    src_err = tmp_path / 'b71_notraps.dewy'
    src_err.write_text('''
rt_helper=(a:int64 b:int64):>int64=>{
    $runtime_checks
    a + b + (a * b)
}

main=():>void & no panics=>{
    let x=rt_helper(10 20)
    printl"{x}"
}
''')
    res = subprocess.run([compiler, 'build', src_err, '-o', tmp_path / 'b71_notraps_bin'],
                         capture_output=True, text=True, timeout=patience(60))
    assert res.returncode != 0
    err = res.stdout + res.stderr
    assert 'may panic' in err and 'fits in int64' in err, err

    # Keep a deferred site even after checking the helper against all its callers.
    src_ok = tmp_path / 'b71_obl.dewy'
    src_ok.write_text('''
$runtime_checks
add2=(a:int64 b:int64):>int64=>a + b
main=():>void=>{
    printl"{add2(3 4)} {add2(int64.max 4)}"
}
''')
    res_obl = subprocess.run(
        [compiler, 'check', '--obligations', src_ok],
        capture_output=True, text=True, timeout=patience(60),
    )
    assert res_obl.returncode == 0, res_obl.stdout + res_obl.stderr
    assert 'fits in int64' in (res_obl.stdout + res_obl.stderr)
