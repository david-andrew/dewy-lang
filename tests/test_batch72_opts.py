"""Focused regression tests for Batch 72 optimizations:
- Wave 1: node_lists_grow guard + inline fast paths in node_set_list_slow/2_slow
- Wave 2: member_lower_table single resize, ref_string_set_type bucketed hash/eq, uu_mk_union fast dedup
- Wave 3: iterative fw_scan with FW_KIND_FLAGS + gen-stamped dedup, ml_slots_grow
- Wave 4: call_value_dispatch guard, NF_BARE flag replacing rfc_pk_bits, int_lit/rfc_dim_any fast paths
- Wave 5: cd_str_sets_any decoupled from cd_fast_member_ok via cd_name_mask bit 4096
- Wave 6: bl_can_emit_header fused pinfo/linfo, param_view_end split, last-stmt implicit_ret
- Wave 7: per-file fact_nd_file_cls cache, single-pass program_callback_checks
- Wave 8-9: packed fo_meta + fo_fn_has_em gating fact_obliged_plain, packed fc_work, fact_join_full,
  __put_mask length 10 guard, CW_ACT_TAB pre-filter, panic_psite_replay fast skip, bk_stmt_loop_*
- Wave 10a: lex() guarded lx_src, cached lx_pad_buf, raw header resets, 8x uint64 spare-EOF zeroing
- Wave 10c: gated decl_bang_warning + raw last-byte '!' check, deferred xl_expected in check_call_expr
- Wave 11: packed CheckerScope entries + packed (idx << 32) | sym in top
- Wave 12: packed int64 return from resolve_type_name & signature_enter, outlined cs_decl_info_push_slow,
  gated signature_finish all_prim param scan
"""
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout, ext='dewy', extra_files=None):
    if extra_files:
        for rel, body in extra_files.items():
            p = tmp_path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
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


def test_unions_string_sets_members_and_lists(compiler, tmp_path):  # noqa: F811
    code = '''
# Exercises Waves 1, 2, 5: node_set_list_slow/2_slow, ref_string_set_type,
# uu_mk_union dedup, and cd_str_sets_any decoupled from cd_fast_member_ok.
Role:type='admin' | 'editor' | 'viewer' | 'guest' | 'owner' | 'audit'
Color:type='red' | 'green' | 'blue' | 'red' | 'blue'

Item:type=[id:int64 name:string weight:int64]
WrapA:type=[x:int64]
WrapB:type=[y:string]
DedupU:type=WrapA | WrapA | WrapB | WrapA | int64 | int64 | none

role_rank=(r:Role):>int64=>{
    $runtime_checks
    if r =? 'owner' {return 5}
    if r =? 'admin' {return 4}
    if r =? 'editor' {return 3}
    if r =? 'viewer' {return 2}
    if r =? 'audit' {return 1}
    0
}

color_score=(c:Color):>int64=>{
    $runtime_checks
    if c =? 'red' {return 10}
    if c =? 'green' {return 20}
    30
}

unpack_u=(u:DedupU):>int64=>{
    $runtime_checks
    if u is? WrapA {return u.x}
    if u is? WrapB {return u.y.length}
    if u is? int64 {return u * 2}
    -7
}

sum12=(a:int64 b:int64 c:int64 d:int64 e:int64 f:int64 g:int64 h:int64 i:int64 j:int64 k:int64 l:int64):>int64=>{
    $runtime_checks
    a + b + c + d + e + f + g + h + i + j + k + l
}

main=():>void=>{
    $runtime_checks
    let it=Item(7 "alpha" 19)
    let xs:array<int64>=[1 2 3 4 5 6 7 8 9 10]
    let msum=it.id + it.name.length + it.weight + xs.length
    let r1=role_rank('owner') + role_rank('editor') + role_rank('guest')
    let c1=color_score('red') + color_score('blue')
    let u1=unpack_u(WrapA(11)) + unpack_u(WrapB("hello")) + unpack_u(9) + unpack_u(none)
    let s12=sum12(1 2 3 4 5 6 7 8 9 10 11 12)
    printl"{msum}|{r1}|{c1}|{u1}|{s12}"
}
'''
    _build_and_compare(compiler, tmp_path, 'b72_unions_strsets', code, '41|8|40|27|78')


def test_closures_calls_baseline_loops_and_facts(compiler, tmp_path):  # noqa: F811
    code = '''
# Exercises Waves 3, 4, 6, 7, 8, 9: iterative fw_scan closures, call_value_dispatch,
# NF_BARE, bl_can_emit_header fused layout + implicit_ret, bk_stmt_loop_*,
# fact_obliged_plain (exact + non-exact), fact_collect, fact_join_full, panic_psite_replay.
Pair:type=[lo:int64 hi:int64]

make_adder=(base:int64 scale:int64):><(x:int64):>int64>=>{
    $runtime_checks
    let bias=base + scale * 2
    (x:int64):>int64=>{
        $runtime_checks
        let inner=(y:int64):>int64=>{
            $runtime_checks
            bias + y * scale
        }
        inner(x) + base
    }
}

apply_cb=(f:<(x:int64):>int64> xs:array<int64>):>int64=>{
    $runtime_checks
    let total:int64=0
    loop x in xs {
        total += f(x)
    }
    total
}

# Implicit return from final expression + branch/loop fact joins + bounds checks.
join_and_loop=(xs:array<int64> flag:bool):>int64=>{
    $runtime_checks
    if xs.length <? 4 {return -1}
    let idx:int64=0
    if flag {
        idx=1
    } else {
        idx=2
    }
    let acc:int64=xs[idx]
    let k:int64=0
    loop k <? xs.length {
        acc += xs[k]
        k += 1
    }
    let rng:int64=0
    loop i in [0..xs.length) {
        rng += xs[i]
    }
    let p=Pair(acc rng)
    p.lo + p.hi
}

# Exact arithmetic (no $runtime_checks) to exercise fo_fn_has_em=true path.
exact_mix=(a:int32 b:int32):>int64=>{
    let x:int64=int64(a) + int64(b)
    if x >? 0 {x * 3} else {x - 3}
}

main=():>void=>{
    $runtime_checks
    let f=make_adder(5 3)
    let xs:array<int64>=[2 4 6 8]
    let cb_sum=apply_cb(@f xs)
    let j1=join_and_loop(xs true)
    let j2=join_and_loop(xs false)
    let em=exact_mix(int32(10) int32(4)) + exact_mix(int32(-5) int32(1))
    printl"{cb_sum}|{j1}|{j2}|{em}"
}
'''
    _build_and_compare(compiler, tmp_path, 'b72_closures_facts', code, '124|44|46|35')


def test_scope_shadowing_signatures_and_lex_cache(compiler, tmp_path):  # noqa: F811
    # Exercises Waves 10a, 10c, 11, 12: packed CheckerScope entries/top with deep
    # shadowing & scope_reset, packed resolve_type_name & signature_enter,
    # signature_finish gated param scan, deferred xl_expected, and multi-file Jo lex().
    jo_helper = '''# Helper Jo module exercising lex() cached lx_pad_buf and spare-EOF zeroing.
helper_add = (a: int, b: int) -> int:
    c = a + b
    d = c * 2
    d + 1
'''
    code = '''
from p"lex_helper.jo" import helper_add

id_gen=<T>(x:T):>T=>x

prim_sig=(a:int64 b:int64 c:int64 d:bool):>int64=>{
    $runtime_checks
    if d {a + b + c} else {a - b + c}
}

Tag:type='ok' | 'warn'
refined_sig=(n:int64<it => 0 <=? it and it <=? 100> tag:Tag):>int64=>{
    $runtime_checks
    if tag =? 'ok' {n + 1} else {n + 2}
}

nested_scopes=(x:int64):>int64=>{
    $runtime_checks
    let a=x + 1
    let out:int64=0
    if x >? 0 {
        let a=x * 10
        let b=a + 2
        if x >? 1 {
            let a=b + 100
            let b=a + 5
            out += a + b
        }
        out += a + b
    }
    loop i in [0..3) {
        let a=i * 7
        out += a
    }
    # Outer `a` must be restored cleanly after nested block & loop scope_reset.
    out + a
}

main=():>void=>{
    $runtime_checks
    let s1=nested_scopes(3)
    let p1=prim_sig(10 4 2 true) + prim_sig(10 4 2 false)
    let r1=refined_sig(10 'ok') + refined_sig(10 'warn')
    let g1=id_gen(42) + id_gen("abc").length
    let h1=helper_add(5 7)
    printl"{s1}|{p1}|{r1}|{g1}|{h1}"
}
'''
    _build_and_compare(
        compiler, tmp_path, 'b72_scopes_sigs', code,
        '356|24|23|45|25',
        extra_files={'lex_helper.jo': jo_helper},
    )


def test_bang_warning_fast_path(compiler, tmp_path):  # noqa: F811
    # Wave 10c: plain Dewy decls skip bang warning with zero warnings;
    # Dewy `name!=val` (missing space before `=` when `name` is already bound) still warns.
    plain_src = tmp_path / 'plain_decl.dewy'
    plain_src.write_text('main=():>void=>{\n    let x=1\n    let y=x + 2\n    printl"{y}"\n}\n')
    plain_out = tmp_path / 'plain_decl'
    r_plain = subprocess.run([compiler, 'build', plain_src, '-o', plain_out],
                             capture_output=True, text=True, timeout=patience(60))
    assert r_plain.returncode == 0, r_plain.stdout + r_plain.stderr
    assert 'warning:' not in r_plain.stderr

    bang_src = tmp_path / 'bang_decl.dewy'
    bang_src.write_text('main=():>void=>{\n    let x=1\n    x!=2\n    printl"{x!}"\n}\n')
    bang_out = tmp_path / 'bang_decl'
    r_bang = subprocess.run([compiler, 'build', bang_src, '-o', bang_out],
                            capture_output=True, text=True, timeout=patience(60))
    assert r_bang.returncode == 0, r_bang.stdout + r_bang.stderr
    assert 'warning:' in r_bang.stderr and 'gives a new name' in r_bang.stderr
