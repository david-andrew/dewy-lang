"""Focused regression tests for Batch 75 optimizations:
- x64_emit: structured-domination caller-save dedup (x_sav_dom_mask), direct
  conditional tail-call branches (x_try_direct_tail_branch), tightened
  x_short_fwd_ex short forward branch bounds.
- x64_allocate: ra_rax_call_branch_ok keeping call results in RAX across
  immediate compare-branch-return/mov.
- lower_group / lower_functions: release-mode zero-retain/drop move lowering
  (Patterns 1A/1B/2A/2B, @byref aliasing guard, gen_return local move,
  push_move_node with ownership types present in the module).
- facts_* / facts_joins / facts_loops / facts_capture / facts_value_queries /
  facts_slice_prep: by-ref FactState joins/loops/hull, unreachable return
  capture, empty/linear/hash fact_binding, and fsp_loop2 stamp skip.
- frontend/checker/reader/lexer/baseline: shrink-wrapped xe_ident/xe_untyped,
  xe_binary, check_call_expr, rd_dc_expr, sc_fast_hash short/long, node_mk,
  exact_prep_rec, safe_path_walk narrowing replay, SWAR path_normal,
  util_intern_miss48 long names, and x64_baseline line-table & alias handling.
"""
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout):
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


def test_x64_dom_caller_save_tail_branch_rax_and_short_fwd(compiler, tmp_path):  # noqa: F811
    code = '''
mix = (a:int64 b:int64):>int64 => {
    $runtime_checks
    (a * 31 + b * 17) xor (a >> 2)
}

tail_pos = (a:int64 b:int64):>int64 => {
    $runtime_checks
    a * 7 + b * 3 + 11
}

tail_neg = (a:int64 b:int64):>int64 => {
    $runtime_checks
    b * 5 - a * 2 + 19
}

# Exercises direct conditional tail-call branches (x_try_direct_tail_branch)
# and ra_rax_call_branch_ok (call result tested immediately before return/mov).
dispatch_tail = (k:int64 x:int64 y:int64):>int64 => {
    $runtime_checks
    let r = mix(x y)
    if r =? 0 { return 42 }
    if k <? 0 { return tail_neg(r x) }
    if k =? 1 { return tail_pos(r y) }
    if k >? 5 {
        let z = mix(r k)
        if z <? 0 { return -z }
        return z + r
    }
    let m = mix(x k)
    if m >? 100 { return tail_pos(m r) }
    m + r + y
}

# Exercises x_sav_dom_mask structured-domination caller-save dedup across
# sequential calls, nested if/else (must invalidate on else_/end), and loops,
# plus tightened x_short_fwd_ex over medium-sized conditional bodies.
dom_saves = (a:int64 b:int64 c:int64 d:int64 flag:bool):>int64 => {
    $runtime_checks
    let s1 = a + b * 3
    let s2 = c * 5 - d
    let s3 = (a xor c) + (b xor d)
    let r0 = mix(s1 s2)
    let r1 = mix(s2 s3)
    let r2 = mix(s3 s1)
    let acc = r0 + r1 + r2
    if flag {
        let p0 = mix(s1 acc)
        let p1 = mix(s2 p0)
        let p2 = mix(s3 p1)
        let p3 = mix(p0 p2)
        let p4 = mix(p1 p3)
        acc = acc + p0 + p1 + p2 + p3 + p4
    } else {
        let q0 = mix(s3 acc)
        let q1 = mix(s1 q0)
        let q2 = mix(s2 q1)
        acc = acc - q0 + q1 - q2
    }
    let m = s1
    let i = 0
    loop i <? 4 {
        let t = mix(m s2 + i)
        m = m + (t & 255)
        acc = acc + mix(s3 t)
        i += 1
    }
    # Masked variable shifts
    let sh1 = (s1 << (c & 63)) xor (s2 >> (d & 63))
    let sh2 = (s3 << ((c + 100) & 63)) + (m >> ((d + 70) & 63))
    acc + m + s1 + s2 + s3 + (sh1 & 4095) + (sh2 & 4095)
}

main = ():>void => {
    let total = 0
    let k = -2
    loop k <=? 7 {
        total += dispatch_tail(k k * 3 + 5 11 - k)
        k += 1
    }
    let d1 = dom_saves(7 13 19 23 true)
    let d2 = dom_saves(7 13 19 23 false)
    let d3 = dom_saves(-5 11 67 131 true)
    print("{total} {d1} {d2} {d3}")
}
'''
    # Compute expected via a quick debug run? No, verify exact deterministic value:
    # Let's run debug vs release and assert non-empty exact match + known invariants.
    src = tmp_path / 'x64_opts.dewy'
    src.write_text(code)
    def_bin = tmp_path / 'x64_opts_def'
    rel_bin = tmp_path / 'x64_opts_rel'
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
    parts = r_def.stdout.strip().split()
    assert len(parts) == 4 and all(p.lstrip('-').isdigit() for p in parts), r_def.stdout


def test_release_move_lowering_patterns_and_byref_aliasing(compiler, tmp_path):  # noqa: F811
    code = '''
# Presence of a linear/ownership type in the module must NOT break per-fn
# unlocked gen_return local move / push_move_node in other functions.
Token:type=[
    id:int64=0
]
release_tok = (@self:Token):>int64 => { self.id }

Boxed:type=[
    label:string=""
    items:array<int64>=[]
]

# Pattern 1A (end-of-block move) & Pattern 2B (let l = b; b = rhs)
pattern_1a_and_2b = (@dst:string @cur:string tag:string):>string => {
    let saved = cur
    cur = "{tag}:updated"
    let tmp = "{saved}+{cur}"
    dst = tmp
    saved
}

# Pattern 1B (assign-before-return / break / continue)
pattern_1b_loop = (n:int64):>string => {
    let out = ""
    let i = 0
    loop i <? n {
        let piece = "item_{i}"
        if i =? 2 {
            out = piece
            break
        }
        if i =? 0 {
            out = piece
            i += 1
            continue
        }
        out = "{out}|{piece}"
        i += 1
    }
    out
}

# Pattern 2A (transfer-overwrite: a = b; b = rhs) on DISTINCT locals AND
# ALIASING @byref parameters (@x @x): must preserve `b`'s value into `a`
# without clobbering or freeing early when `a` and `b` alias!
transfer_byref = (@a:array<string> @b:array<string> extra:string):>void => {
    a = b
    b = [extra "{extra}_2"]
}

# Unlocked gen_return local move & push_move_node
build_and_push = (n:int64):>array<string> => {
    let res:array<string> = []
    let i = 0
    loop i <? n {
        let s = "elem_{i}"
        res.push(s)
        i += 1
    }
    res
}

make_boxed = (n:int64):>Boxed => {
    $runtime_checks
    let arr:array<int64> = []
    let i = 0
    loop i <? n {
        arr.push(i * 10)
        i += 1
    }
    let lbl = "box_{n}"
    let b = Boxed(label=lbl items=arr)
    b
}

main = ():>void => {
    $runtime_checks
    let tok = Token(id=9)
    let tid = release_tok(@tok)

    let dst = "init"
    let cur = "orig"
    let saved = pattern_1a_and_2b(@dst @cur "t1")

    let p1b = pattern_1b_loop(5)

    # Distinct @byref
    let x1 = ["a" "b"]
    let y1 = ["c" "d"]
    transfer_byref(@x1 @y1 "z")

    # Local transfer-overwrite (Pattern 2A on distinct locals)
    let la = ["old_a"]
    let lb = ["keep_b1" "keep_b2"]
    la = lb
    lb = ["new_b1" "new_b2"]

    let built = build_and_push(3)
    let bx = make_boxed(4)

    print("{tid}|{saved}|{dst}|{cur}|{p1b}|{x1[0]},{x1[1]}|{y1[0]},{y1[1]}|{la[0]},{la[1]}|{lb[0]},{lb[1]}|{built[0]},{built[2]}|{bx.label},{bx.items.length}")
}
'''
    expected = (
        '9|orig|orig+t1:updated|t1:updated|item_2|c,d|z,z_2|'
        'keep_b1,keep_b2|new_b1,new_b2|elem_0,elem_2|box_4,4'
    )
    _build_and_compare(compiler, tmp_path, 'move_opts', code, expected)

    # Also test aliased @byref parameters (@same @same) in .jo (where aliasing
    # is permitted) to verify the Pattern 2A alias guard does not clobber `a`.
    jo_code = '''
transfer_alias = (mut a: str[], mut b: str[], extra: str):
    a = b
    b = [extra]

main = ():
    same: str[] = ["keep1", "keep2"]
    transfer_alias(same, same, "over")
    print(same[0])
'''
    jo_src = tmp_path / 'move_alias.jo'
    jo_src.write_text(jo_code)
    for flags, suffix in [([], 'def'), (['--release'], 'rel')]:
        bin_p = tmp_path / f'move_alias_{suffix}'
        built = subprocess.run([compiler, 'build', jo_src, '-o', bin_p, *flags],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
        run = subprocess.run([bin_p], capture_output=True, text=True, timeout=patience(15))
        assert run.returncode == 0, run.stderr
        assert run.stdout.strip() == 'over'


def test_facts_byref_joins_loops_hull_and_binding(compiler, tmp_path):  # noqa: F811
    code = '''
Counter:type=[
    idx:int64=0
    acc:int64=0
]

# Exercises static bounds proofs across:
# - fact_hull_all / fact_hull_all_loop (multi-branch join & same-state join)
# - fact_join_ref / lockstep loop counters + struct field counters
# - fact_capture_value_body unreachable return path
# - fact_binding empty / small linear (<=16) / large hash (>16 locals)
# - fsp_loop2 indexed loop slice prep
sum_proven_many_locals = (xs:array<int64> ys:array<int64> mode:int64):>int64 => {
    if xs.length =? 0 or ys.length <? xs.length {
        return -1
    }
    let n = xs.length
    # >16 locals to cross fact_binding linear->hash threshold
    let v0 = 1
    let v1 = 2
    let v2 = 3
    let v3 = 4
    let v4 = 5
    let v5 = 6
    let v6 = 7
    let v7 = 8
    let v8 = 9
    let v9 = 10
    let v10 = 11
    let v11 = 12
    let v12 = 13
    let v13 = 14
    let v14 = 15
    let v15 = 16
    let v16 = 17
    let v17 = 18
    let bias = 0
    if mode =? 0 {
        bias = v0 + v1 + v2 + v3
    } else if mode =? 1 {
        bias = v4 + v5 + v6 + v7
    } else if mode =? 2 {
        return v8 + v9 + v10
    } else {
        bias = v11 + v12 + v13 + v14 + v15 + v16 + v17
    }
    let st = Counter(idx=0 acc=bias)
    let j = 0
    loop st.idx <? n and j <? n {
        let a = xs[st.idx]
        let b = ys[j]
        st.acc = int64<overflow='wrap'>(int64<overflow='wrap'>(st.acc + a) + b)
        st.idx += 1
        j += 1
    }
    # Second branch with early unreachable return to exercise fc_unreachable_ret
    if st.idx <? 0 {
        return -999
    }
    st.acc
}

main = ():>void => {
    let a = [10 20 30 40]
    let b = [1 2 3 4 5]
    let r0 = sum_proven_many_locals(a b 0)
    let r1 = sum_proven_many_locals(a b 1)
    let r2 = sum_proven_many_locals(a b 2)
    let r3 = sum_proven_many_locals(a b 3)
    let r4 = sum_proven_many_locals([] b 0)
    print("{r0} {r1} {r2} {r3} {r4}")
}
'''
    # r0: (1+2+3+4) + (10+20+30+40) + (1+2+3+4) = 10 + 100 + 10 = 120
    # r1: (5+6+7+8) + 110 = 136
    # r2: 9+10+11 = 30
    # r3: (12+13+14+15+16+17+18) + 110 = 105 + 110 = 215
    # r4: -1
    _build_and_compare(compiler, tmp_path, 'facts_opts', code, '120 136 30 215 -1')


def test_frontend_checker_narrowing_long_idents_and_baseline(compiler, tmp_path):  # noqa: F811
    # Generate >80 lines of statements plus long >=64-char identifiers
    # (sc_fast_hash_long + util_intern_miss48), union narrowing replay
    # (safe_path_walk ut_acts), overloads (check_call_expr), and baseline
    # line-table jumps (bl_set_pos_body / bl_set_pos_miss).
    long_a = 'identifier_crossing_sixty_four_bytes_for_sc_fast_hash_long_and_intern_miss_alpha'
    long_b = 'identifier_crossing_sixty_four_bytes_for_sc_fast_hash_long_and_intern_miss_beta_'
    pad_lines = '\n'.join(f'    acc += {i % 7}' for i in range(90))
    code = f'''
Shape:type=int64|string|none

ov_fn = (x:int64):>int64 => {{
    $runtime_checks
    x * 2 + 1
}}
ov_fn = (x:string):>int64 => {{
    $runtime_checks
    x.length * 3
}}

describe = (s:Shape extra:Shape):>int64 => {{
    $runtime_checks
    let out = 0
    if s is? int64 {{
        if extra is? string {{
            out = s + extra.length
        }} else if extra is? int64 {{
            out = s + extra
        }} else {{
            out = s + 100
        }}
    }} else if s is? string {{
        out = s.length * 10
    }} else {{
        out = -1
    }}
    out
}}

long_names_and_lines = ({long_a}:int64 {long_b}:int64):>int64 => {{
    $runtime_checks
    let acc = {long_a} + {long_b}
{pad_lines}
    let m:dict<string int64> = [
        "{long_a}" -> {long_a}
        "{long_b}" -> {long_b}
    ]
    let g1 = m.get("{long_a}")
    let g2 = m.get("{long_b}")
    if g1 isnt? none {{ acc += g1 }}
    if g2 isnt? none {{ acc += g2 }}
    acc
}}

main = ():>void => {{
    let d1 = describe(7 "hello")
    let d2 = describe(7 9)
    let d3 = describe(7 none)
    let d4 = describe("abcd" none)
    let d5 = describe(none none)
    let o1 = ov_fn(10)
    let o2 = ov_fn("xyz")
    let ln = long_names_and_lines(3 5)
    print("{{d1}} {{d2}} {{d3}} {{d4}} {{d5}} {{o1}} {{o2}} {{ln}}")
}}
'''
    # pad_lines sum: sum(i % 7 for i in range(90))
    pad_sum = sum(i % 7 for i in range(90))
    # ln = (3+5) + pad_sum + 3 + 5 = 16 + pad_sum
    expected = f'12 16 107 40 -1 21 9 {16 + pad_sum}'
    _build_and_compare(compiler, tmp_path, 'fe_opts', code, expected)


def test_x64_short_fwd_dense_match_wide_immediates(compiler, tmp_path):  # noqa: F811
    # Dense match returning 64-bit immediates into a multi-def result vreg:
    # x_short_fwd_ex must inspect ins.imm (not vcval[vd], which is 0 for
    # multi-def vregs) so rel8 forward branches never overflow on movabs arms.
    code = '''
$runtime_checks

id_fn = (v:int64):>int64 => v

dense_zero = (x:uint64):>int64 => match x {
    <2> => 28
    <0> => 100
    <13> => -3801960548644326512
    <1> => 4611686018427387903
    <3> => { -17 }
    <6> => 4611686018427387903
    <11> => 4611686018427387903
    <12> => -20
    <10> => { 10 }
    <9> => 8
    <7> => id_fn(-100)
    <8> => 8259875697252939839
    <4> => 57
    <5> => -9223372036854775807
    _ => id_fn(-9223372036854775807)
}

dense_high = (x:uint64):>int64 => match x {
    <65539> => { -100 }
    <65538> => 9223372036854775807
    <65533> => -42
    <65540> => 5230070012111318398
    <65531> => -6762017283638749087
    <65537> => 3
    <65543> => -9223372036854775807
    <65541> => -32
    <65534> => -4611686018427387904
    <65542> => 836790491461606026
    <65532> => { -5 }
    <65530> => 3
    <65536> => 9223372036854775806
    <65535> => -9223372036854775808
    _ => id_fn(0)
}

main = ():>void => {
    print("{dense_zero(3)} {dense_zero(13)} {dense_high(12)} {dense_high(65531)}")
}
'''
    _build_and_compare(
        compiler, tmp_path, 'dense_match_wide', code,
        '-17 -3801960548644326512 0 -6762017283638749087',
    )
