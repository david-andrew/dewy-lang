"""Focused regression tests for Batch 70 optimizations:
- Flat contiguous template cloning for generic function bodies (node_clone_template)
- MlSlot UFCS family cache (non-struct, struct/enum, and minted `type of` fallback)
- Zero-copy direct call fast path (rfc_direct_fast), single-fit slow path,
  multi-overload rfc_try_cand_extra, and xe_one_value / values-pack calls
- Exact preparation / static width fast paths, fact_set_bound COW, and diverging
  undo trails in fc_match and fc_coalesce_iflet
- vd_decl Dewy primitive fast paths, decl_values expression kinds, binary_rest
  fast paths, resolve_type_name scope/file caches, and signature_finish all_prim
- x64_baseline direct x_hdr emitters (bl_copy_mem/bl_zero_mem movdqu, BL_TI_WRAP,
  bl_plain_local_reg, bl_call_pos, bl_bounds_check, bl_add_m64_imm/bl_cmp_m64_imm
  across disp8/disp32 and imm8/imm32, bl_try_direct_call_args/bl_eval_call)
- Release-mode x_cold_br_end tail sinking outside loops and DWARF/line-table varints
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
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout


def test_template_cloning_ufcs_minted_and_calls(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks

Boxed:type=<T>[val:T]
Point:type=[x:int64 y:int64]
BaseErr:type=type of error & [code:int64]
SubErr:type=type of BaseErr & [extra:int64]

# Generic body with default args, nested generic call, and lambda to exercise node_clone_template.
wrap_val=<T>(x:T):>Boxed<T>=>Boxed<T>(x)

transform_and_apply=<T>(x:T scale:int64=2):>int64=>{
    let b=wrap_val(x)
    let f=(k:int64):>int64=>k * scale + 1
    f(int64(b.val))
}

# UFCS methods on primitive, struct, and minted nominal error hierarchy.
scale_by=(self:int64 k:int64):>int64=>self * k
norm1=(self:Point bias:int64):>int64=>self.x + self.y + bias
err_code=(self:BaseErr):>int64=>self.code + 100
err_total=(self:SubErr):>int64=>self.code * 10 + self.extra

# Overloaded functions to exercise resolve_fn_call_slow / rfc_try_cand_extra.
score=(a:int64):>int64=>a + 1
score=(a:int64 b:int64):>int64=>a * 3 + b
score=(a:string):>int64=>a.length

# Self-recursive direct call (first-call rfc_direct_fast + recursion).
fib=(n:int64):>int64=>{
    if n <=? 1 {return n}
    fib(n - 1) + fib(n - 2)
}

# Multi-return values pack vs single value (xe_one_value).
pair_vals=(a:int64 b:int64):>(int64 int64)=>(a + b a - b)

main=():>void=>{
    let g1=transform_and_apply(int64(5))
    let g2=transform_and_apply(int32(4) 3)
    let g3=transform_and_apply(uint16(6) 4)
    let u1=int64(7).scale_by(2)
    let u2=Point(3 4).norm1(1)
    let be=BaseErr(9)
    let u3=be.err_code
    let se=SubErr(2 5)
    let u4=se.err_code + se.err_total
    let ov=score(10) + score(4 5) + score("hello")
    let f7=fib(7)
    let (ps pd)=pair_vals(11 4)
    printl"{g1}|{g2}|{g3}|{u1}|{u2}|{u3}|{u4}|{ov}|{f7}|{ps}|{pd}"
}
'''
    _build_and_compare_default_vs_release(
        compiler, tmp_path, 'b70_tpl_ufcs', code, '11|13|25|14|8|109|127|33|13|15|7',
    )


def test_facts_exact_vardecl_binary_and_sigs(compiler, tmp_path):  # noqa: F811
    code = '''
# Refined signature + all-primitive signature to exercise signature_finish & resolve_type_name.
clamp_pos=(x:int64<v => v >=? 0 and v <=? 1000>):>int64=>x + 1
plain_add=(a:int64<v => v >=? 0 and v <=? 100> b:int64<v => v >=? 0 and v <=? 100>):>int64=>a + b

# fc_match diverging non-last/non-wild arms undo trail + fact_set_bound COW.
classify_and_index=(xs:array<int64> k:int64):>int64=>{
    if xs.length <? 4 {return -1}
    let idx:int64=match k {
        <0> => return 100
        <1> => return 200
        <2> => 2
        _ => 3
    }
    xs[idx]
}

# fc_coalesce_iflet diverging coalesce undo trail.
coal_diverge=(xs:array<int64> opt:int64?):>int64=>{
    let v=opt ?? return -7
    if v >=? 0 and v <? xs.length {
        return xs[v]
    }
    v
}

# binary_rest fast paths: shifts, floats, option ==/!= none, ptr +/- int, ptr ==/!= ptr.
test_binary_ops=():>int64=>$unsafe {
    $runtime_checks
    let sh=(int64(1) << 5) + (int64(64) >> 2)
    let fl=3.5 + 1.5 - 0.5
    let o1:int64?=none
    let o2:int64?=42
    let ob=(if o1 =? none {1} else {0}) + (if o2 not=? none {2} else {0})
    let arr:array<int64>=[10 20 30 40]
    let p=arr.ptr
    let p2=p + 2
    let p1=p2 - 1
    let pnull=uint64(0) as ptr<int64>
    let pb=(if p not=? pnull {4} else {0}) + (if pnull =? (uint64(0) as ptr<int64>) {8} else {0})
    # decl_values: cast, coalesce, logic ops, none.
    let v_cast=int64(fl * 2.0)
    let v_coal=o2 ?? 0
    let v_logic=not false and (true or false)
    let v_none:int64?=none
    let extra=(if v_logic {1} else {0}) + (if v_none =? none {2} else {0})
    sh + ob + pb + p1[0] + v_cast + v_coal + extra
}

main=():>void=>{
    let xs:array<int64>=[5 15 25 35]
    let m0=classify_and_index(xs 0)
    let m1=classify_and_index(xs 1)
    let m2=classify_and_index(xs 2)
    let m9=classify_and_index(xs 9)
    let c0=coal_diverge(xs none)
    let c1=coal_diverge(xs 1)
    let c2=coal_diverge(xs 9)
    let s1=clamp_pos(plain_add(3 4))
    let b=test_binary_ops()
    printl"{m0}|{m1}|{m2}|{m9}|{c0}|{c1}|{c2}|{s1}|{b}"
}
'''
    _build_and_compare_default_vs_release(
        compiler, tmp_path, 'b70_facts_bin', code, '100|200|25|35|-7|15|9|8|137',
    )


def test_baseline_direct_xhdr_and_release_cold_sink(compiler, tmp_path):  # noqa: F811
    # Include >130 blank/comment lines before a helper to also exercise 2-byte line-table deltas.
    filler = '\n'.join('# pad' for _ in range(140))
    code = f'''
$runtime_checks

S16:type=[a:int64 b:int64]
S24:type=[a:int64 b:int64 c:int64]
S32:type=[a:int64 b:int64 c:int64 d:int64]
S48:type=[a:int64 b:int64 c:int64 d:int64 e:int64 f:int64]
S64:type=[a:int64 b:int64 c:int64 d:int64 e:int64 f:int64 g:int64 h:int64]

# Exercise bl_copy_mem / bl_zero_mem movdqu paths and sret aggregate return + 1..7 args.
make_s32=(a:int64 b:int64 c:int64 d:int64):>S32=>S32(a b c d)
sum7=(a:int64 b:int64 c:int64 d:int64 e:int64 f:int64 g:int64):>int64=>a + b + c + d + e + f + g
id1=(x:int64):>int64=>x + 10

# Exercise BL_TI_WRAP, bl_add_m64_imm/bl_cmp_m64_imm with disp8/disp32 and imm8/imm32,
# bl_plain_local_reg inside and outside loops, and release x_cold_br_end tail sinking.
cold_sink_and_frame=(n:int64 flag:bool):>int64=>{{
    if flag {{return -99}}
    let z16=S16(1 2)
    let z24=S24(3 4 5)
    let z32=make_s32(6 7 8 9)
    let z48=S48(1 2 3 4 5 6)
    let z64=S64(1 2 3 4 5 6 7 8)
    # After >180 bytes of locals, `far_acc` lives at offset > 128 (disp32!).
    let far_acc:int64=0
    let near_acc:int64=0
    far_acc += 5
    far_acc += 500
    if far_acc >? 100 and far_acc <? 1000 {{
        near_acc += 7
    }}
    let c32=z32
    let c48=z48
    let c64=z64
    let w:int64<overflow='wrap'>=int64<overflow='wrap'>(0x7FFFFFFFFFFFFFF0)
    w=w + int64<overflow='wrap'>(32)
    let w_low=int64(uint64<overflow='wrap'>(w) & uint64(0xFF))
    let arr:array<int64>=[10 20 30 40 50]
    let loop_sum:int64=0
    loop i in [0..n) {{
        if i <? arr.length {{
            loop_sum += arr[i]
        }}
    }}
    let s1=id1(far_acc)
    let s7=sum7(z16.a z24.c c32.d c48.f c64.h near_acc loop_sum)
    s1 + s7 + w_low
}}
{filler}
far_line_helper=(x:int64):>int64=>x * 3

main=():>void=>{{
    let a=cold_sink_and_frame(4 false)
    let b=cold_sink_and_frame(4 true)
    let c=far_line_helper(12)
    printl"{{a}}|{{b}}|{{c}}"
}}
'''
    # Expected calculation for cold_sink_and_frame(4, false):
    # far_acc = 505, near_acc = 7
    # w = 0x7FFFFFFFFFFFFFF0 + 32 = 0x8000000000000010 -> w_low = 0x10 = 16
    # loop_sum = 10 + 20 + 30 + 40 = 100
    # s1 = id1(505) = 515
    # s7 = sum7(1, 5, 9, 6, 8, 7, 100) = 136
    # a = 515 + 136 + 16 = 667; b = -99; c = 36
    _build_and_compare_default_vs_release(
        compiler, tmp_path, 'b70_bl_xhdr', code, '667|-99|36',
    )
