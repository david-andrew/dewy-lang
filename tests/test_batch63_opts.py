"""Regression tests for Batch 63 optimizations:
- Wave 1A/1B: xe_binary single-literal int fast paths, opt_cleanup last_pure_dst, lexer cold paths
- Wave 2A/2B: prelude lx_body_end unit-span reuse, mono_fn/exact_prep/node_clone/str_data/rd_dc_source_int_slow
- Wave 3A/4B: fact_capture/fact_constant/facts_index_writes promotion & read-only fact_projection_*_ref
- Wave 3B: MlSlot NamedFamily cache & invalidation, outlined check_call_expr/vd_decl
- Wave 4A: compact ST CALL_RC_INC/CALL_RC_DEC helpers (single-thread and MT spawn), copy_at skip, pow2 mul lea/shl
- Wave 4B: layout_cache_padded prefix check & pre-sized name lookup arrays
- Wave 4C/4D: parse_binary_cont, str_data_id name_hash reuse, hash_bytes 2x unroll, checker_fields exit_name,
  arithmetic_calls cached interns, lx_intern_finish 9-16B reuse, xz_walk, BlCallMeta target_lf, bk_stmt_loop_counted
"""
import os
import subprocess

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


def test_wave1_and_4a_binary_fast_paths_pow2_mul_and_st_rc_helpers(compiler, tmp_path):
    """Single-literal xe_binary fast paths, opt_cleanup last_pure_dst, pow2 mul lea/shl,
    copy_at skip, CachePadded layout prefix check, and compact ST CALL_RC_INC/CALL_RC_DEC
    (both pure single-thread and multi-thread spawn activating __mt_active)."""
    src = tmp_path / 'w4a_rc_mul.dewy'
    src.write_text(
        '$runtime_checks\n'
        'Rec:type = [\n'
        '    tag:string\n'
        '    nums:array<int64>\n'
        '    note:string\n'
        ']\n'
        'CachePadFake:type = [\n'
        '    v:int64\n'
        ']\n'
        'pow2_ops = (x:int64):>int64 => {\n'
        '    let a = x * 2\n'
        '    let b = 2 * x\n'
        '    let c = x * 4\n'
        '    let d = x * 8\n'
        '    let e = x * 16\n'
        '    let f = x * 64\n'
        '    let g = x * 1\n'
        '    let h = x * 0\n'
        '    let w = int64<overflow=\'wrap\'>(x) * int64<overflow=\'wrap\'>(32)\n'
        '    a + b + c + d + e + f + g + h + int64(w)\n'
        '}\n'
        'lit_bin = (x:int64):>int64 => {\n'
        '    let r = (x + 7) + (7 + x) + (100 - x) + (x - 3)\n'
        '    let ok = (x <? 10) and (10 >? x) and (x <=? 5) and (5 >=? x) and (x not=? 0) and (5 =? x)\n'
        '    if ok { r + 1 } else { r }\n'
        '}\n'
        'dup_rec = (r:Rec):>Rec => {\n'
        '    let c = r\n'
        '    c\n'
        '}\n'
        'worker = (r:Rec cp:CachePadded<Atomic<int64>>):>int64 => {\n'
        '    let local_copy = dup_rec(r)\n'
        '    cp.value.add(1 \'acq_rel\');\n'
        '    local_copy.nums.length + local_copy.tag.length\n'
        '}\n'
        'main = ():>void | Canceled | OutOfMemory => {\n'
        '    let p1 = pow2_ops(5)\n'
        '    let p2 = pow2_ops(-3)\n'
        '    let lb = lit_bin(5)\n'
        '    let r0 = Rec[tag="hello" nums=[10 20 30] note="world"]\n'
        '    let r1 = dup_rec(r0)\n'
        '    let r2 = r1\n'
        '    let cp = CachePadded[atomic(int64(41))]\n'
        '    let fake = CachePadFake[v=9]\n'
        '    concurrent {\n'
        '        let t = spawn worker(r2 cp)\n'
        '    }\n'
        '    let joined = t or_throw\n'
        '    let after = cp.value.load\'acquire\'\n'
        '    print("{p1} {p2} {lb} {r0.nums[1]} {r1.note} {joined} {after} {fake.v}")\n'
        '}\n',
        encoding='utf-8',
    )
    # pow2_ops(x): (2+2+4+8+16+64+1+0+32)*x = 129*x -> 645, -387
    # lit_bin(5): 12 + 12 + 95 + 2 = 121, ok=true -> 122
    # joined: 3 + 5 = 8; after: 42; fake.v: 9
    expected = '645 -387 122 20 world 8 42 9'
    assert _build_and_run(compiler, src, tmp_path / 'w4a_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w4a_rel', release=True) == expected
    assert _build_and_run(
        compiler, src, tmp_path / 'w4a_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected

    # Pure single-thread program exercising rc_assume_st ST CALL_RC_INC/CALL_RC_DEC
    src_st = tmp_path / 'w4a_st_rc.dewy'
    src_st.write_text(
        '$runtime_checks\n'
        'Pair:type = [a:string b:array<int64>]\n'
        'clone_sum = (p:Pair):>int64 => {\n'
        '    let q = p\n'
        '    let r = q\n'
        '    r.a.length + r.b.length + r.b[0]\n'
        '}\n'
        'main = ():>void | Canceled | OutOfMemory => {\n'
        '    let p = Pair[a="dewy" b=[7 8 9]]\n'
        '    let s = clone_sum(p) + clone_sum(p)\n'
        '    print("{s} {p.a} {p.b[2]}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, src_st, tmp_path / 'w4a_st_dbg', release=False) == '28 dewy 9'
    assert _build_and_run(compiler, src_st, tmp_path / 'w4a_st_rel', release=True) == '28 dewy 9'


def test_wave3b_mlslot_namedfamily_cache_and_invalidation(compiler, tmp_path):
    """MlSlot NamedFamily bare-call cache handles overloads, generics, local shadowing,
    UFCS vs bare calls of the same name, and recursive/callback BlCallMeta target_lf."""
    src = tmp_path / 'w3b_named.dewy'
    src.write_text(
        '$runtime_checks\n'
        'Box:type = [\n'
        '    n:int64\n'
        ']\n'
        'pick = (x:int64):>int64 => x + 1\n'
        'pick = (x:int64 y:int64):>int64 => x + y * 10\n'
        'pick = (b:Box):>int64 => b.n * 100\n'
        'id_val = <T>(v:T):>T => v\n'
        'fact_rec = (n:int64):>int64 => {\n'
        '    if n <=? 1 { return 1 }\n'
        '    n * fact_rec(n - 1)\n'
        '}\n'
        'apply_cb = (f:<(x:int64):>int64> x:int64):>int64 => f(x) + f(x + 1)\n'
        'shadow_test = ():>int64 => {\n'
        '    let a = pick(3)\n'
        '    let b = pick(3 4)\n'
        '    let c = Box[n=2].pick()\n'
        '    let d = pick(Box[n=5])\n'
        '    let pick = (z:int64):>int64 => z + 50\n'
        '    let e = pick(7)\n'
        '    a + b + c + d + e\n'
        '}\n'
        'main = ():>void | Canceled | OutOfMemory => {\n'
        '    let s = shadow_test()\n'
        '    let g1 = id_val(11)\n'
        '    let g2 = id_val("ok")\n'
        '    let f5 = fact_rec(5)\n'
        '    let cb = apply_cb((x:int64):>int64 => x * 3 4)\n'
        '    print("{s} {g1} {g2} {f5} {cb}")\n'
        '}\n',
        encoding='utf-8',
    )
    # a=4, b=43, c=200, d=500, e=57 -> s=804
    # cb: 12 + 15 = 27
    expected = '804 11 ok 120 27'
    assert _build_and_run(compiler, src, tmp_path / 'w3b_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w3b_rel', release=True) == expected


def test_wave3a_and_4b_facts_projection_and_index_writes(compiler, tmp_path):
    """Shared FactState read-only projection queries, facts_index_writes promotion,
    and counted value blocks with branching/loops."""
    src = tmp_path / 'w3a_facts.dewy'
    src.write_text(
        '$runtime_checks\n'
        'sum_window = (xs:array<int64> lo:int64 hi:int64):>int64 => {\n'
        '    if lo <? 0 or hi >? xs.length or lo >? hi { return -1 }\n'
        '    let total:int64 = 0\n'
        '    let i = lo\n'
        '    loop i <? hi {\n'
        '        let v = xs[i]\n'
        '        if v >? 0 { total += v }\n'
        '        else { total -= v }\n'
        '        i += 1\n'
        '    }\n'
        '    total\n'
        '}\n'
        'mutate_indexed = (@xs:array<int64>):>int64 => {\n'
        '    if xs.length <? 3 { return 0 }\n'
        '    let a = xs[0]\n'
        '    xs[1] = a + 5\n'
        '    xs[2] = xs[1] * 2\n'
        '    let out = {\n'
        '        let x = xs[0]\n'
        '        let y = xs[1]\n'
        '        let z = xs[2]\n'
        '        x + y + z\n'
        '    }\n'
        '    out\n'
        '}\n'
        'main = ():>void | Canceled | OutOfMemory => {\n'
        '    let xs:array<int64> = [4 -3 7 -2 9]\n'
        '    let s1 = sum_window(xs 1 4)\n'
        '    let s2 = sum_window(xs 0 xs.length)\n'
        '    let s3 = sum_window(xs -1 2)\n'
        '    let m = mutate_indexed(@xs)\n'
        '    print("{s1} {s2} {s3} {m} {xs[1]} {xs[2]}")\n'
        '}\n',
        encoding='utf-8',
    )
    # s1: |-3| + 7 + |-2| = 12; s2: 4+3+7+2+9 = 25; s3 = -1
    # mutate: xs[0]=4, xs[1]=9, xs[2]=18 -> m = 31
    expected = '12 25 -1 31 9 18'
    assert _build_and_run(compiler, src, tmp_path / 'w3a_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w3a_rel', release=True) == expected


def test_wave4c_str_data_hash_bytes_arith_and_parser_cont(compiler, tmp_path):
    """str_data_id name_hash reuse, hash_bytes 2x unroll across lengths, arithmetic_calls
    cached interns, checker_fields exit_code, 9-16B identifiers, and Jo parse_binary_cont."""
    src_dewy = tmp_path / 'w4c_dewy.dewy'
    src_dewy.write_text(
        '$runtime_checks\n'
        'CustomInfo:type = [\n'
        '    exit_code:int64\n'
        '    label_name_nine:string\n'
        '    ident_ten_chars:int64\n'
        '    ident_sixteen_ch:int64\n'
        ']\n'
        'arith_suite = (a:int64 b:int64):>int64 => {\n'
        '    let q1 = a // b\n'
        '    let m1 = a % b\n'
        '    let q2 = a // 8\n'
        '    let m2 = a % 8\n'
        '    let p1 = 2 ^ 6\n'
        '    let f1 = (15.0 / 4.0)\n'
        '    let f_int = int64(f1 * 4.0)\n'
        '    q1 + m1 + q2 + m2 + p1 + f_int\n'
        '}\n'
        'main = ():>void | Canceled | OutOfMemory => {\n'
        '    let s_empty = ""\n'
        '    let s_short = "abc"\n'
        '    let s_mid = "0123456789abcdef01234567"\n'
        '    let s_long1 = "The quick brown fox jumps over the lazy dog 0123456789 ABCDEFGHIJKLMNOPQRSTUVWXYZ !@#$%^&*()"\n'
        '    let s_long2 = "The quick brown fox jumps over the lazy dog 0123456789 ABCDEFGHIJKLMNOPQRSTUVWXYZ !@#$%^&*()"\n'
        '    let ci = CustomInfo[exit_code=7 label_name_nine=s_short ident_ten_chars=10 ident_sixteen_ch=16]\n'
        '    let ar = arith_suite(37 5)\n'
        '    let same_long = s_long1 =? s_long2\n'
        '    let big_int = 0x1_0000 + 0b1010_0101 + 0o77\n'
        '    print("{s_empty.length} {s_short.length} {s_mid.length} {s_long1.length} {same_long} {ci.exit_code + ci.ident_ten_chars + ci.ident_sixteen_ch} {ar} {big_int}")\n'
        '}\n',
        encoding='utf-8',
    )
    # s_long1 len = 92
    # ci sum = 7 + 10 + 16 = 33
    # arith_suite(37, 5): q1=7, m1=2, q2=4, m2=5, p1=64, f_int=15 -> 97
    # big_int: 65536 + 165 + 63 = 65764
    expected_dewy = '0 3 24 92 true 33 97 65764'
    assert _build_and_run(compiler, src_dewy, tmp_path / 'w4c_dewy_dbg', release=False) == expected_dewy
    assert _build_and_run(compiler, src_dewy, tmp_path / 'w4c_dewy_rel', release=True) == expected_dewy

    src_jo = tmp_path / 'w4c_jo.jo'
    src_jo.write_text(
        'struct Pair: x: int; y: int\n'
        'zero = () -> int: 5\n'
        'one = (a: int) -> int: a * 2\n'
        'two = (a: int, b: int) -> int: a + b * 3\n'
        'main = ():\n'
        '    p = Pair(x = 7, y = 9)\n'
        '    xs = [10, 20, 30]\n'
        '    a = p.x + p.y\n'
        '    b = zero() + one(4) + one(p.x) + two(2, 3) + two(a, 1)\n'
        '    c = xs[0] + xs[2] + (1 + 2) + (a - 3)\n'
        '    long_ident_nine = 11\n'
        '    long_ident_sixte = 22\n'
        '    long_ident_sevent = 33\n'
        '    print("{a} {b} {c} {long_ident_nine + long_ident_sixte + long_ident_sevent}")\n',
        encoding='utf-8',
    )
    # a = 16
    # b = 5 + 8 + 14 + 11 + 19 = 57
    # c = 10 + 30 + 3 + 13 = 56
    # idents = 66
    expected_jo = '16 57 56 66'
    assert _build_and_run(compiler, src_jo, tmp_path / 'w4c_jo_dbg', release=False) == expected_jo
    assert _build_and_run(compiler, src_jo, tmp_path / 'w4c_jo_rel', release=True) == expected_jo
    assert _build_and_run(
        compiler, src_jo, tmp_path / 'w4c_jo_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected_jo


def test_mono_fn_recheck_after_decimal_and_open_error(compiler, tmp_path):
    """mono_fn fast path must still check fns[mf].ret != 0 when decimal_restore
    or open_error_prepare resets a function's ret back to 0 for re-checking."""
    src = tmp_path / 'mono_retry.dewy'
    src.write_text(
        'best_of = (xs:array<float64>) => {\n'
        '    let best = 0.0\n'
        '    loop x in xs { if x >? best { best = x } }\n'
        '    best\n'
        '}\n'
        'scale = (v:float64):>float64 => v * 2.0\n'
        'read_rec = (n:int64):>int64 | error => {\n'
        '    if n >? 1 { return read_rec(n - 1) }\n'
        '    if n =? 1 { return error"short" & [bit=n] }\n'
        '    return 42\n'
        '}\n'
        'main = () => {\n'
        '    let b = best_of([1.5 3.25 2.0])\n'
        '    let f:float64 = 1.25\n'
        '    let a = 0.0\n'
        '    let s = scale(a)\n'
        '    a = f\n'
        '    let tag = match read_rec(3) {\n'
        '        e:error & [bit:int64] => "{e.message}:{e.bit}"\n'
        '        v:int64 => "val:{v}"\n'
        '        e:error => "{e}"\n'
        '    }\n'
        '    let ok = match read_rec(0) {\n'
        '        v:int64 => v\n'
        '        e:error => -1\n'
        '    }\n'
        '    print("{b} {s} {a} {tag} {ok}")\n'
        '}\n',
        encoding='utf-8',
    )
    expected = '3.25 0.0 1.25 short:1 42'
    assert _build_and_run(compiler, src, tmp_path / 'mono_retry_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'mono_retry_rel', release=True) == expected

