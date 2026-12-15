"""Regression tests for Batch 62 optimizations:
- Wave 1: compact .rodata Dewy symbol dispatch (dewy_lexer/dewy_frontend)
- Wave 2A/2B: cold string interning & call resolution guards
- Wave 3A: fact_capture slice marks, fact_new pushes, x_code pre-reserve
- Wave 3B: arrlen lowering/M_HDR, non-stable iconst CSE, nonneg arrlen cmps, brif fusion
- Wave 4A: baseline block stacks, signature_leave, call resolve guards
- Wave 4B: opt_cleanup dead overwritten def elimination & direct ret_in_rax
- Wave 5A: lazy fact_cmp index (<=8 flat / >8 hash), cached diff adjacency, join prefixes
- Wave 5B: pre-reserved baseline emitter stacks & bl_set_pos_body fast path
- Wave 6A: AVX2/scalar sc_next_line0 string scan, keyword unpack, block list & dwarf chunk hoists
- Wave 6B: call_member/call_by_name/call_member_callable fast paths & PE_CONT 125/126/127 split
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


def test_wave3b_arrlen_cse_nonneg_cmps_and_brif_fusion(compiler, tmp_path):
    """arrlen M_HDR across element writes vs push/pop/clear/resize, empty/null arrays,
    signed negative index comparisons against .length, and brif fusion."""
    src = tmp_path / 'w3b_arrlen.dewy'
    src.write_text(
        '$runtime_checks\n'
        'check_neg_cmp = (idx:int64 xs:array<int64>):>int64 => {\n'
        '    let r:int64 = 0\n'
        '    if idx <? xs.length { r += 1 }\n'
        '    if idx >=? xs.length { r += 2 }\n'
        '    if xs.length >? idx { r += 4 }\n'
        '    if xs.length <=? idx { r += 8 }\n'
        '    if idx <? 0 { r += 16 }\n'
        '    if xs.length =? 0 { r += 32 }\n'
        '    if xs.length not=? 0 { r += 64 }\n'
        '    r\n'
        '}\n'
        'check_mut_len = ():>int64 => {\n'
        '    let xs:array<int64> = []\n'
        '    let a = xs.length\n'
        '    let z0 = if xs.length =? 0 { 1 } else { 0 }\n'
        '    xs.push(10)\n'
        '    xs.push(20)\n'
        '    let b = xs.length\n'
        '    xs[0] = 99\n'
        '    let c = xs.length\n'
        '    let d = xs[0]\n'
        '    let popped = xs.pop()\n'
        '    let e = xs.length\n'
        '    xs.resize(5)\n'
        '    let g = xs.length\n'
        '    xs.clear()\n'
        '    let f = xs.length\n'
        '    a * 100000 + z0 * 10000 + b * 1000 + c * 100 + e * 10 + g + f + d + popped\n'
        '}\n'
        'check_str_len = (s:string):>int64 => {\n'
        '    let n = s.length\n'
        '    if n =? 0 { return 100 }\n'
        '    if s.length >? 0 { return n + 1 }\n'
        '    -1\n'
        '}\n'
        'main = ():>void => {\n'
        '    let empty:array<int64> = []\n'
        '    let three:array<int64> = [4 5 6]\n'
        '    let n0 = check_neg_cmp(-1 empty)\n'
        '    let n1 = check_neg_cmp(-1 three)\n'
        '    let n2 = check_neg_cmp(0 empty)\n'
        '    let n3 = check_neg_cmp(0 three)\n'
        '    let n4 = check_neg_cmp(3 three)\n'
        '    let m = check_mut_len()\n'
        '    let s0 = check_str_len("")\n'
        '    let s1 = check_str_len("hello")\n'
        '    print("{n0} {n1} {n2} {n3} {n4} {m} {s0} {s1}")\n'
        '}\n',
        encoding='utf-8',
    )
    # n0 (-1 vs 0): <(+1), >(+4), <0(+16), ==0(+32) = 53
    # n1 (-1 vs 3): <(+1), >(+4), <0(+16), !=0(+64) = 85
    # n2 (0 vs 0): >=(+2), <=(+8), ==0(+32) = 42
    # n3 (0 vs 3): <(+1), >(+4), !=0(+64) = 69
    # n4 (3 vs 3): >=(+2), <=(+8), !=0(+64) = 74
    # m: a=0, z0=1, b=2, c=2, e=1, g=5, f=0, d=99, popped=20 -> 10000+2000+200+10+5+0+99+20 = 12334
    expected = '53 85 42 69 74 12334 100 6'
    assert _build_and_run(compiler, src, tmp_path / 'w3b_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w3b_rel', release=True) == expected
    assert _build_and_run(
        compiler, src, tmp_path / 'w3b_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected


def test_wave4b_dead_def_cleanup_and_direct_ret_in_rax(compiler, tmp_path):
    """opt_cleanup overwritten dead defs and x_ret_direct across multi-def/multi-use returns."""
    src = tmp_path / 'w4b_opt.dewy'
    src.write_text(
        '$runtime_checks\n'
        'step = (x:int64):>int64 => x * 3 + 1\n'
        'dead_overwrites = (a:int64 b:int64):>int64 => {\n'
        '    let v = a + 10\n'
        '    v = b * 2\n'
        '    v = v + step(a)\n'
        '    let u = step(b)\n'
        '    u = step(v)\n'
        '    if a >? b {\n'
        '        let w = step(a)\n'
        '        w = w + u\n'
        '        return w\n'
        '    }\n'
        '    let r = step(u)\n'
        '    r\n'
        '}\n'
        'main = ():>void => {\n'
        '    let x1 = dead_overwrites(5 2)\n'
        '    let x2 = dead_overwrites(2 5)\n'
        '    print("{x1} {x2}")\n'
        '}\n',
        encoding='utf-8',
    )
    # x1 (5, 2): v = 4 + 16 = 20; u = step(20) = 61; a>b -> w = step(5) + 61 = 16 + 61 = 77
    # x2 (2, 5): v = 10 + 7 = 17; u = step(17) = 52; r = step(52) = 157
    expected = '77 157'
    assert _build_and_run(compiler, src, tmp_path / 'w4b_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w4b_rel', release=True) == expected


def test_wave5a_facts_cmp_index_diff_adj_and_joins(compiler, tmp_path):
    """Exercises >8 comparison terms (hash index), multi-hop diff adjacency cache + rollback,
    and aligned fact_join_full prefixes."""
    src = tmp_path / 'w5a_facts.dewy'
    src.write_text(
        '$runtime_checks\n'
        'deep_facts = (xs:array<int64> a:int64 b:int64 c:int64 d:int64 e:int64 f:int64 g:int64 h:int64 flag:bool):>int64 => {\n'
        '    if a <? 0 or a >=? b or b >=? c or c >=? d or d >=? e or e >=? f or f >=? g or g >=? h or h >=? xs.length {\n'
        '        return -1\n'
        '    }\n'
        '    # >8 distinct comparison terms + multi-hop chain a < b < c < d < e < f < g < h < xs.length\n'
        '    let s = xs[a] + xs[b] + xs[c] + xs[d] + xs[e] + xs[f] + xs[g] + xs[h]\n'
        '    let extra:int64 = 0\n'
        '    if flag {\n'
        '        if a + 1 <=? b and b + 1 <=? c and c + 1 <=? d {\n'
        '            extra = xs[a] + xs[d]\n'
        '        } else {\n'
        '            extra = xs[b]\n'
        '        }\n'
        '    } else {\n'
        '        if e + 1 <=? f and f + 1 <=? g and g + 1 <=? h {\n'
        '            extra = xs[e] + xs[h]\n'
        '        } else {\n'
        '            extra = xs[g]\n'
        '        }\n'
        '    }\n'
        '    # Join after branches: original chain still holds for all indices\n'
        '    s + extra + xs[a] + xs[h]\n'
        '}\n'
        'main = ():>void => {\n'
        '    let xs:array<int64> = [1 2 3 4 5 6 7 8 9 10]\n'
        '    let r1 = deep_facts(xs 0 1 2 3 4 5 6 7 true)\n'
        '    let r2 = deep_facts(xs 0 1 2 3 4 5 6 7 false)\n'
        '    let r3 = deep_facts(xs 0 1 2 3 4 5 6 10 true)\n'
        '    print("{r1} {r2} {r3}")\n'
        '}\n',
        encoding='utf-8',
    )
    # s = 1+2+3+4+5+6+7+8 = 36
    # r1: extra = 1+4 = 5; +1+8 = 50
    # r2: extra = 5+8 = 13; +1+8 = 58
    # r3: -1
    expected = '50 58 -1'
    assert _build_and_run(compiler, src, tmp_path / 'w5a_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w5a_rel', release=True) == expected


def test_wave5b_wave6a_baseline_stacks_and_avx2_string_scan(compiler, tmp_path):
    """Pre-reserved baseline stacks (nested scopes, defers, loops, break/continue, early return),
    AVX2 vs scalar sc_next_line0 string scanning across 32-byte boundaries/escapes/interpolations,
    and compact Dewy symbol/keyword dispatch."""
    src = tmp_path / 'w5b_w6a.dewy'
    src.write_text(
        '$runtime_checks\n'
        'trace_defer = (@log:array<int64> n:int64):>int64 => {\n'
        '    defer { log.push(100 + n) }\n'
        '    let acc:int64 = 0\n'
        '    loop i in [0..n) {\n'
        '        defer { log.push(i) }\n'
        '        if i =? 1 { continue }\n'
        '        if i =? 4 { break }\n'
        '        acc += i * 10\n'
        '        if acc >? 40 { return acc }\n'
        '    }\n'
        '    acc\n'
        '}\n'
        'main = ():>void => {\n'
        '    let log:array<int64> = []\n'
        '    let r = trace_defer(@log 6)\n'
        '    # Long strings (>32 and >96 bytes) testing escapes and interpolations around 32B boundaries\n'
        '    let k = 7\n'
        '    let s_plain = "0123456789abcdef0123456789abcdef0123456789abcdef"\n'
        '    let s_esc = "0123456789abcdef0123456789abcde\\"quoted\\"\\\\tail"\n'
        '    let s_interp = "0123456789abcdef0123456789abcde_{k}_0123456789abcdef0123456789abcdef_{k + 1}"\n'
        '    let s_empty = ""\n'
        '    let ok = (1 <? 2) and (2 <=? 2) and (3 >? 2) and (3 >=? 3) and (4 not=? 5) and (true xor false) and not (false or false)\n'
        '    let log_sum:int64 = 0\n'
        '    loop v in log { log_sum = log_sum * 10 + v }\n'
        '    print("{r} {log.length} {log[log.length - 1]} {s_plain.length} {s_esc.length} {s_interp.length} {s_empty.length} {ok}")\n'
        '}\n',
        encoding='utf-8',
    )
    # trace_defer(6): i=0 acc=0 defer->0; i=1 continue defer->1; i=2 acc=20 defer->2;
    # i=3 acc=50 (>40 -> return 50) defer->3, outer defer->106; log = [0,1,2,3,106], len=5, last=106
    # s_plain len=48; s_esc: 31 + 1(") + 6 + 1(") + 1(\) + 4 = 44; s_interp: 32 + 1(7) + 34 + 1(8) = 68
    expected = '50 5 106 48 44 68 0 true'
    assert _build_and_run(compiler, src, tmp_path / 'w6a_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w6a_rel', release=True) == expected
    assert _build_and_run(
        compiler, src, tmp_path / 'w6a_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected


def test_wave6b_callable_fields_and_jo_pe_cont_parsing(compiler, tmp_path):
    """call_member_callable hoisted field loop, receiver_literal_hint guard,
    and PE_CONT 125/126/127 + cached and/or/xor in Jo parser_expr."""
    src_dewy = tmp_path / 'w6b_dewy.dewy'
    src_dewy.write_text(
        '$runtime_checks\n'
        'Holder:type = [\n'
        '    bias:int64\n'
        '    fn_field:<(x:int64):>int64>\n'
        ']\n'
        'inc = (x:int64):>int64 => x + 10\n'
        'main = ():>void => {\n'
        '    let h = Holder[bias=3 fn_field=@inc]\n'
        '    let a = h.fn_field(5)\n'
        '    let xs:array<int64> = [1 2 3].copy()\n'
        '    xs.push(4)\n'
        '    print("{a} {xs.length} {xs[3]}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, src_dewy, tmp_path / 'w6b_dewy_dbg') == '15 4 4'
    assert _build_and_run(compiler, src_dewy, tmp_path / 'w6b_dewy_rel', release=True) == '15 4 4'

    src_jo = tmp_path / 'w6b_jo.jo'
    src_jo.write_text(
        'eval_ops = (a: int, b: int, xs: int[]) -> int:\n'
        '    p = (a > 0 and b > 0) or (a == 0 xor b == 0)\n'
        '    q = 9 not in xs\n'
        '    c = xs[0] as int + xs.len() as int\n'
        '    r = (if p: 10 else: 0) + (if q: 1 else: 0) + c\n'
        '    r\n'
        'main = ():\n'
        '    long_s = "abcdefghijklmnopqrstuvwxyz0123456789_\\"esc\\"_end"\n'
        '    print("{eval_ops(1, 2, [3, 4])} {eval_ops(0, 0, [9])} {long_s.len()}")\n',
        encoding='utf-8',
    )
    # eval_ops(1,2,[3,4]): p=true(10), q=true(1), c=3+2=5 -> 16
    # eval_ops(0,0,[9]): p=false(0), q=false(0), c=9+1=10 -> 10
    # long_s: 26 + 10 + 1 + 1(") + 3 + 1(") + 4 = 46
    expected_jo = '16 10 46'
    assert _build_and_run(compiler, src_jo, tmp_path / 'w6b_jo_dbg') == expected_jo
    assert _build_and_run(compiler, src_jo, tmp_path / 'w6b_jo_rel', release=True) == expected_jo
    assert _build_and_run(
        compiler, src_jo, tmp_path / 'w6b_jo_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected_jo
