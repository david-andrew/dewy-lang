"""Focused regression tests for Batch 73 optimizations (Waves 1-13):
- Waves 1-3: narrow_by fast paths, mut_alias_check/field_list/method_name_for, inline binary RHS,
  rfc_direct_fast, negative otl_cache non-evicting, ci_create_fn_inst 1/2/3-targ
- Waves 4-6: stmt_assign (local/global/late-global), decl_values, exact_int_result, vd_decl,
  tf_nd_seen, values_settled_in stamping, exact_prep_rec fast paths, baseline local map, lazy bodies
- Waves 7-8: fact_proj_neg_mask + fact_terms_reset, signature_finish any_ref_shape + membership,
  fn_sig_slow nested/non-nested formals & mutmask, written_param_incompat overload filtering,
  bl_eval_binary/bl_emit_assign tinfo dedup
- Waves 9-10: habit &x fast skip + word_in inline diagnostics, db_finish_function param fast path,
  rd_dc_fact_result_next pointer stepping, narrow_by opt-rest/position-guard, effect_plain/share
- Waves 11-13: slim rd_dc_function_literal/arguments/statement/body_within (incl. return tuples,
  named/scoped args, generics), packed x64_line_table, tagged str_tab_slots, 2-bit flat dir_proven
  and 1-bit exact_word_reads bitsets, iu_src_mask compound index updates, dewy_len_check,
  uu_mk_union T|none fast path, dw_with_methods reuse, refine_storage, fact_binding pointer step,
  masked mutmask shifts in call_candidate_cost_pos/bl_try_direct_call_args, bl_emit_defers_pop.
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


def test_overloads_generics_unions_and_narrowing(compiler, tmp_path):  # noqa: F811
    code = '''
# Exercises written_param_incompat (primitives, structs, arrays, maps, tuples, lambdas,
# generics), negative otl_cache, ci_create_fn_inst 1/2/3-targ, uu_mk_union T|none & A|B,
# narrow_by (or-istype, none-neq opt-rest, positive/negative position guards), and refine_storage.
BoxA:type=[val:int64]
BoxB:type=[tag:string n:int64]
ItemU:type=BoxA | BoxB | int64

pick = ((x:int64):>int64 => { $runtime_checks x + 1 }) &
       ((x:string):>int64 => { $runtime_checks x.length + 10 }) &
       ((xs:array<int64>):>int64 => { $runtime_checks xs.length + 100 }) &
       ((m:dict<string int64>):>int64 => { $runtime_checks m.length + 200 }) &
       ((b:BoxA):>int64 => { $runtime_checks b.val + 300 }) &
       ((f:<(int64):>int64>):>int64 => { $runtime_checks f(5) + 400 }) &
       ((p:[int64 string]):>int64 => { $runtime_checks p[0] + p[1].length + 500 })

id1 = <A>(a:A):>A => { $runtime_checks a }
pair2 = <A B>(a:A b:B):>int64 => { $runtime_checks 1 }
triple3 = <A B C>(a:A b:B c:C):>int64 => { $runtime_checks 3 }

narrow_union = (u:ItemU):>int64 => {
    $runtime_checks
    if u is? BoxA or u is? BoxB {
        if u is? BoxA { return u.val }
        return u.n + u.tag.length
    }
    u * 3
}

opt_rest = (a:int64 | none b:string | none):>int64 => {
    $runtime_checks
    if a not=? none and b not=? none {
        return a + b.length
    }
    if a =? none { return -1 }
    a * 2
}

pos_guards = (xs:array<int64> i:int64):>int64 => {
    $runtime_checks
    if i >=? 0 and i <? xs.length {
        return xs[i]
    }
    if i >=? -3 and i <? 0 {
        return i * 10
    }
    0
}

main = ():>void => {
    $runtime_checks
    let r1 = pick(4) + pick("hi") + pick([1 2 3]) + pick(["a" -> 1 "b" -> 2])
    let r2 = pick(BoxA(7)) + pick((v:int64):>int64 => v * 2) + pick([9 "abc"])
    let g = id1(11) + pair2(1 "x") + triple3(1 "x" true)
    let nu = narrow_union(BoxA(5)) + narrow_union(BoxB("ok" 8)) + narrow_union(4)
    let or1 = opt_rest(10 "hey") + opt_rest(6 none) + opt_rest(none "z")
    let pg = pos_guards([10 20 30] 1) + pos_guards([10 20 30] -2) + pos_guards([10 20 30] 9)
    printl"{r1}|{r2}|{g}|{nu}|{or1}|{pg}"
}
'''
    # r1: 5 + 12 + 103 + 202 = 322
    # r2: 307 + 410 + 512 = 1229
    # g: 11 + 1 + 3 = 15
    # nu: 5 + 10 + 12 = 27
    # or1: 13 + 12 + (-1) = 24
    # pg: 20 + (-20) + 0 = 0
    _build_and_compare(compiler, tmp_path, 'b73_overloads_narrow', code, '322|1229|15|27|24|0')


def test_facts_dir_proven_exact_and_index_updates(compiler, tmp_path):  # noqa: F811
    code = '''
# Exercises dir_proven 2-bit flat bitset (static proven bounds, loop rollback,
# multi-function reset), fact_proj_neg_mask + fact_terms_reset, exact_word_reads +
# exact_progress_math bitsets, iu_src_mask compound index updates, fact_binding pointer
# step, refine_storage, and effect_plain/effect_share.
Positive:type = int64<v => v >? 0>

sum_proven = (xs:array<int64>):>int64 => {
    let total:int64 = 0
    let i:int64 = 0
    loop i <? xs.length {
        total = total + xs[i]
        i = i + 1
    }
    total
}

sum_exact_counter = (xs:array<int64>):>int => {
    let total:int = 0
    let i:int = 0
    loop i <? xs.length {
        total = total + xs[i]
        i = i + 1
    }
    total
}

bump_indexed = (@xs:array<int64> idx:int64 delta:int64):>void => {
    $runtime_checks
    if idx >=? 0 and idx <? xs.length {
        xs[idx] += delta
        xs[idx] -= 1
    }
}

add_positive = (a:Positive b:Positive):>int64 => {
    a + b
}

proj_lengths = (xs:array<int64> s:string m:dict<string int64>):>int64 => {
    let acc:int64 = 0
    if xs.length >? 0 { acc += xs[0] }
    if s.length >? 0 { acc += s.length }
    if m.length >? 0 { acc += m.length }
    acc
}

main = ():>void => {
    $runtime_checks
    let xs:array<int64> = [3 5 7 9]
    let s1 = sum_proven(xs)
    let s2 = sum_exact_counter(xs)
    bump_indexed(@xs 2 10)
    let s3 = sum_proven(xs)
    let p = add_positive(4 6)
    let pl = proj_lengths(xs "hello" ["k" -> 1 "m" -> 2])
    printl"{s1}|{s2}|{s3}|{p}|{pl}"
}
'''
    # s1: 24, s2: 24, xs[2]=7+10-1=16 => s3: 33, p: 10, pl: 3 + 5 + 2 = 10
    _build_and_compare(compiler, tmp_path, 'b73_facts_exact_iu', code, '24|24|33|10|10')


def test_reader_calls_defers_globals_and_strings(compiler, tmp_path):  # noqa: F811
    code = '''
# Exercises rd_dc_function_literal (named/mut/default/nested/lambda/return-tuple),
# rd_dc_arguments (named args, scoped let args), db_finish_function, stmt_assign
# (local/global/late-global), dw_with_methods, bl_try_direct_call_args + mutmask shifts,
# bl_emit_defers_pop, str_data_h (many distinct & repeated strings), and x64_line_table.
Counter:type = [
    n:int64 = 0
]

bump = (@self:Counter delta:int64 = 1):>int64 => {
    $runtime_checks
    self.n += delta
    self.n
}

let g_acc:int64 = 0

mutate_many = (@a:int64 b:int64 @c:int64 d:int64 @e:int64):>int64 => {
    $runtime_checks
    a += b
    c += d
    e += a + c
    a + c + e
}

pair_ret = (x:int64 y:int64):>(int64 int64) => {
    $runtime_checks
    return x + 1, y + 2
}

with_defers = (x:int64):>int64 => {
    $runtime_checks
    let res:int64 = x
    {
        defer { g_acc += 10 }
        defer { g_acc += 1 }
        res += 5
    }
    res
}

str_pool = ():>int64 => {
    $runtime_checks
    let parts:array<string> = ["" "a" "ab" "abc" "abcd" "alpha" "beta" "gamma" "delta" "epsilon" "alpha" "beta" "zeta" "eta" "theta" "iota" "kappa" "lambda" "mu" "short1" "short2" "short3" "medium_string_value_01" "medium_string_value_02" "medium_string_value_01" "" "end_marker_xyz"]
    let total:int64 = 0
    loop s in parts { total += s.length }
    total
}

let g_late:int64 = 40

main = ():>void => {
    $runtime_checks
    let c = Counter(2)
    let c1 = c.bump()
    let c2 = c.bump(delta=4)
    let a:int64 = 1
    let cc:int64 = 2
    let e:int64 = 3
    let m = mutate_many(@a 10 @cc 20 @e)
    let (p0 p1) = pair_ret(let t = 7  t  y=8)
    let d = with_defers(3)
    g_late += 2
    let sp = str_pool()
    printl"{c1}|{c2}|{m}|{a},{cc},{e}|{p0},{p1}|{d}|{g_acc}|{g_late}|{sp}"
}
'''
    # c1=3, c2=7
    # a=11, cc=22, e=3+33=36, m=11+22+36=69
    # p0=8, p1=10
    # d=8, g_acc=11, g_late=42
    # sp: 10 + 26 + 38 + 18 + 66 + 14 = 172
    _build_and_compare(compiler, tmp_path, 'b73_reader_defers_str', code, '3|7|69|11,22,36|8,10|8|11|42|172')


def test_dewy_len_and_jo_habit_diagnostics(compiler, tmp_path):  # noqa: F811
    # 1. Dewy `.len` on array still reports Dewy's `.length` diagnostic (dewy_len_check).
    bad_len = tmp_path / 'bad_len.dewy'
    bad_len.write_text('main=():>void=>{\n    $runtime_checks\n    let xs:array<int64>=[1 2 3]\n    printl"{xs.len}"\n}\n')
    r = subprocess.run([compiler, 'build', bad_len, '-o', tmp_path / 'bad_len_out'],
                       capture_output=True, text=True, timeout=patience(60))
    assert r.returncode != 0
    assert '.length' in (r.stdout + r.stderr)

    # 2. Jo `&x` valid addr-of compiles cleanly (parser_expr habit fast skip),
    #    while `&&` and `def` still report habit hints (parser_shared inline word checks).
    ok_addr = tmp_path / 'ok_addr.jo'
    ok_addr.write_text('inc = (p: *int):\n    p[0] = p[0] + 1\nmain = () -> int:\n    x = 41\n    inc(&x)\n    print("{x}\\n")\n    return 0\n')
    r_ok = subprocess.run([compiler, 'build', ok_addr, '-o', tmp_path / 'ok_addr_out'],
                          capture_output=True, text=True, timeout=patience(60))
    assert r_ok.returncode == 0, r_ok.stdout + r_ok.stderr
    run_ok = subprocess.run([tmp_path / 'ok_addr_out'], capture_output=True, text=True, timeout=patience(15))
    assert run_ok.returncode == 0 and run_ok.stdout.strip() == '42'

    bad_and = tmp_path / 'bad_and.jo'
    bad_and.write_text('main = () -> int:\n    if true && false:\n        return 1\n    return 0\n')
    r_and = subprocess.run([compiler, 'build', bad_and, '-o', tmp_path / 'bad_and_out'],
                           capture_output=True, text=True, timeout=patience(60))
    assert r_and.returncode != 0
    assert 'and' in (r_and.stdout + r_and.stderr).lower()

    bad_def = tmp_path / 'bad_def.jo'
    bad_def.write_text('def foo():\n    return 1\n')
    r_def = subprocess.run([compiler, 'build', bad_def, '-o', tmp_path / 'bad_def_out'],
                           capture_output=True, text=True, timeout=patience(60))
    assert r_def.returncode != 0
    assert 'there is no `def`' in (r_def.stdout + r_def.stderr)

    # 3. Forward call with nested array literal to a shaped NDArray parameter whose
    #    signature has not been resolved yet still runs shaped_row_arguments (tf_nd_seen gate).
    bad_shape = tmp_path / 'bad_shape.dewy'
    bad_shape.write_text('two_rows = (g:array<int length=[2 _]>) => printl(g.length)\nmain = () => two_rows([[1 2] [3 4] [5 6]])\n')
    r_shp = subprocess.run([compiler, 'build', bad_shape, '-o', tmp_path / 'bad_shape_out'],
                           capture_output=True, text=True, timeout=patience(60))
    assert r_shp.returncode != 0
    assert 'refinement refuted' in (r_shp.stdout + r_shp.stderr)

    # 4. Ternary if-expression wrapped in exprstmt preserves exact_marks during fact capture.
    ternary_exact = tmp_path / 'ternary_exact.dewy'
    ternary_exact.write_text(
        'step = (p:int64 k:int64):>int64 => {\n'
        '    if k >? 0 { return if p <? k p else k - 1 }\n'
        '    0\n'
        '}\n'
        'main = ():>void => printl"{step(5 3)}|{step(1 3)}"\n'
    )
    r_te = subprocess.run([compiler, 'build', ternary_exact, '-o', tmp_path / 'ternary_exact_out'],
                          capture_output=True, text=True, timeout=patience(60))
    assert r_te.returncode == 0, r_te.stdout + r_te.stderr
    run_te = subprocess.run([tmp_path / 'ternary_exact_out'], capture_output=True, text=True, timeout=patience(15))
    assert run_te.returncode == 0 and run_te.stdout.strip() == '2|1'

    # 5. Binding a 0-arg multi-value function via ident before values_any is set packs cleanly.
    mv_ident = tmp_path / 'mv_ident.dewy'
    mv_ident.write_text(
        'pair = ():>(int64 int64) => (1 2)\n'
        'add2 = (a:int b:int) => a + b\n'
        'main = ():>void => {\n'
        '    let p = pair\n'
        '    let (a b) = p\n'
        '    printl"{add2(p)}|{a + b}"\n'
        '}\n'
    )
    r_mv = subprocess.run([compiler, 'build', mv_ident, '-o', tmp_path / 'mv_ident_out'],
                          capture_output=True, text=True, timeout=patience(60))
    assert r_mv.returncode == 0, r_mv.stdout + r_mv.stderr
    run_mv = subprocess.run([tmp_path / 'mv_ident_out'], capture_output=True, text=True, timeout=patience(15))
    assert run_mv.returncode == 0 and run_mv.stdout.strip() == '3|3'
