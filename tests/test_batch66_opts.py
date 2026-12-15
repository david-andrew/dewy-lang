"""Regression tests for Batch 66 optimizations:
- Wave 1: lower_ptr_reads alignment-mask read-only recognition, zero-alloc path_eq_lib,
  RC-free string byte pointer reads, prelude_demand_multi pooling, fact_obliged fast paths
- Wave 2: lazy ci_inst1/ci_inst2 (>8), fast sanitize, fc_coalesce_iflet, resolve_fn_call_slow,
  elf_format open-first output creation (fresh, overwrite, symlink/read-only fallback)
- Wave 3: x64_baseline loop-reg skip in non-sp_mode, resolve_fn_call read-only args
  (exact family, dim/row rewrite, empty binds), xe_binary fast ops & quantity multiply
- Wave 4: release RA top-level conditional weighting and loop/cold-call callee-save scaling
- Wave 5A: open-row non-global read skipping, local-place skip in effect_access, and
  allocation-free / bitmask effect_contracts_hold
- Wave 5B: safe_path_walk flat ut_acts replay, ut_deps, ut_fn_has_narrow fallback,
  flat reader heads, ut_leaf_tbl, ut_edges bit-scan, ut_acc fast path
- Wave 5E: lx_intern_finish 32-bit sl loads and name_find_raw inline n>8 loop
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


def test_wave1_ptr_reads_alignment_mask_and_elf_overwrite(compiler, tmp_path):
    """Exercises lower_ptr_reads alignment mask on shared array pointers and
    elf_format open-first creation, overwrite, and read-only fallback."""
    src = tmp_path / 'b66_w1.dewy'
    src.write_text(
        '$runtime_checks\n'
        'check_align = (xs:array<uint8>):>int64 => $unsafe {\n'
        '    let p = xs.ptr\n'
        '    let a = (p as uint64) & uint64(7)\n'
        '    int64(p[0]) + int64(p[xs.length - 1]) + (if a <? uint64(8) { 100 } else { 0 })\n'
        '}\n'
        'main = ():>void => {\n'
        '    let s = "hello_world_0123456789"\n'
        '    let xs = s as array<uint8>\n'
        '    let ys = xs\n'
        '    let v = check_align(xs)\n'
        '    let shared = if $unsafe (xs.ptr =? ys.ptr) { 1 } else { 0 }\n'
        '    print("{v} {shared}")\n'
        '}\n',
        encoding='utf-8',
    )
    out = tmp_path / 'b66_elf_out'
    # Fresh file
    assert _build_and_run(compiler, src, out, release=False) == '261 1'
    # Overwrite existing executable
    assert _build_and_run(compiler, src, out, release=True) == '261 1'
    # Overwrite a read-only file (triggers O_CREAT|O_TRUNC failure -> unlink fallback)
    os.chmod(out, 0o444)
    assert _build_and_run(compiler, src, out, release=False) == '261 1'


def test_wave3_4_baseline_loops_xe_binary_and_release_ra(compiler, tmp_path):
    """Exercises x64_baseline loop/non-loop codegen, xe_binary bitwise/div/quantity ops,
    resolve_fn_call generic/empty-binds, and release RA top-level conditional & loop weighting."""
    src = tmp_path / 'b66_w34.dewy'
    src.write_text(
        '$runtime_checks\n'
        'from units import m\n'
        'cold_sink = (x:int64):>int64 => x * 3 + 7\n'
        'straight_cond = (a:int64 b:int64 c:int64 d:int64):>int64 => {\n'
        '    let x = a + b\n'
        '    let y = c * 2 - d\n'
        '    if a >? 100 {\n'
        '        if b >? 100 {\n'
        '            return cold_sink(x) + cold_sink(y) + cold_sink(a + d)\n'
        '        }\n'
        '        return cold_sink(x) + y\n'
        '    }\n'
        '    let q = (x // 3) + (y % 5)\n'
        '    let bits = ((x & 0xFF) | (y << 2)) xor (d >> 1)\n'
        '    q + bits + x + y\n'
        '}\n'
        'loop_crossing = (n:int64 seed:int64):>int64 => {\n'
        '    let acc:int64 = seed\n'
        '    let bonus:int64 = seed + 5\n'
        '    loop i in [0..n) {\n'
        '        acc += i * 2 + bonus\n'
        '        if i =? n - 1 {\n'
        '            acc += cold_sink(bonus)\n'
        '        }\n'
        '    }\n'
        '    acc + bonus\n'
        '}\n'
        'id_gen = <T>(v:T):>T => v\n'
        'main = ():>void => {\n'
        '    let s1 = straight_cond(12 7 9 4)\n'
        '    let s2 = straight_cond(120 5 9 4)\n'
        '    let s3 = straight_cond(120 150 9 4)\n'
        '    let l1 = loop_crossing(6 3)\n'
        '    let d = 3m * 4m\n'
        '    let g = id_gen(42)\n'
        '    print("{s1} {s2} {s3} {l1} {d} {g}")\n'
        '}\n',
        encoding='utf-8',
    )
    out_dbg = _build_and_run(compiler, src, tmp_path / 'b66_w34_dbg', release=False)
    out_rel = _build_and_run(compiler, src, tmp_path / 'b66_w34_rel', release=True)
    assert out_dbg == out_rel
    # Verify exact values:
    # s1: x=19, y=14, q=6+4=10, bits=((19)|(56)) xor 2 = 59 xor 2 = 57 -> 10+57+19+14 = 100
    # s2: x=125, y=14, cold_sink(125)+14 = 382+14 = 396
    # s3: x=270, y=14, cold_sink(270)+cold_sink(14)+cold_sink(124) = 817+49+379 = 1245
    # l1: seed=3, bonus=8; loop i=0..5: 3 + sum(2i+8) = 3 + 30 + 48 = 81; +cold_sink(8)=31 -> 112; +8 = 120
    assert out_dbg.startswith('100 396 1245 120 ') and out_dbg.endswith(' 42')


def test_wave5a_open_and_closed_effect_contracts(compiler, tmp_path):
    """Exercises open-row non-global read skipping, local-place skip in effect_access,
    allocation-free effect_contracts_hold, and preserved rejection for closed rows / alloc."""
    ok_src = tmp_path / 'b66_eff_ok.dewy'
    ok_src.write_text(
        '$no_hidden_costs\n'
        'W:type = int64<overflow=\'wrap\'>\n'
        'State:type = [a:array<W length=8>=[] b:array<W length=8>=[] n:W=0]\n'
        'step = (@s:State x:W):>W & no allocates & no blocks => {\n'
        '    let tmp:array<W length=8> = []\n'
        '    loop i in [0..8) {\n'
        '        tmp[i] = s.a[i] + s.b[i] + x\n'
        '        s.a[i] = tmp[i]\n'
        '    }\n'
        '    s.n += 1\n'
        '    s.a[0] + s.n\n'
        '}\n'
        'main = ():>void => {\n'
        '    $no_hidden_costs=false\n'
        '    let st = State[]\n'
        '    let r = step(@st 5)\n'
        '    print("{r}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, ok_src, tmp_path / 'b66_eff_ok', release=False) == '6'

    # Open row still rejects forbidden allocation
    bad_alloc = tmp_path / 'b66_eff_bad_alloc.dewy'
    bad_alloc.write_text(
        'State:type = [xs:array<int64>]\n'
        'grow = (@s:State x:int64):>void & no allocates & no blocks => {\n'
        '    s.xs.push(x)\n'
        '}\n'
        'main = ():>void => {\n'
        '    let s = State[[]]\n'
        '    grow(@s 1)\n'
        '}\n',
        encoding='utf-8',
    )
    res_alloc = _build(compiler, bad_alloc, tmp_path / 'b66_eff_bad_alloc')
    assert res_alloc.returncode != 0
    assert 'effect contract violation' in (res_alloc.stdout + res_alloc.stderr)

    # Closed no_effects row still rejects reading a mutable parameter or global
    bad_read = tmp_path / 'b66_eff_bad_read.dewy'
    bad_read.write_text(
        'let g_counter:int64 = 7\n'
        'peek = ():>int64 & no_effects => g_counter\n'
        'main = ():>void => {\n'
        '    g_counter += 1\n'
        '    print("{peek()}")\n'
        '}\n',
        encoding='utf-8',
    )
    res_read = _build(compiler, bad_read, tmp_path / 'b66_eff_bad_read')
    assert res_read.returncode != 0
    assert 'effect contract violation' in (res_read.stdout + res_read.stderr)


def test_wave5b_safe_path_rewalk_and_narrow_fallback(compiler, tmp_path):
    """Exercises ut_acts replay on re-walked functions (loop + mutual flow),
    ut_fn_has_narrow fallback when root.contains(p) guards a path, and struct-ctor field flow."""
    src = tmp_path / 'b66_ut.dewy'
    src.write_text(
        '$runtime_checks\n'
        'Holder:type = [p:Path label:string]\n'
        'forward_a = (root:Path s:string n:int64):>Path => {\n'
        '    let cur:Path = p"{root}/{s}"\n'
        '    loop i in [0..n) {\n'
        '        cur = forward_b(cur i)\n'
        '    }\n'
        '    cur\n'
        '}\n'
        'forward_b = (q:Path i:int64):>Path => {\n'
        '    if i >? 0 { return q }\n'
        '    let h = Holder[q "ok"]\n'
        '    h.p\n'
        '}\n'
        'guarded_read = (root:Path name:string):>void => {\n'
        '    let cand:Path = p"{root}/{name}"\n'
        '    if root.contains(cand) {\n'
        '        printl(cand.exists)\n'
        '    }\n'
        '}\n'
        'unguarded_read = (root:Path name:string):>void => {\n'
        '    let cand = forward_a(root name 2)\n'
        '    printl(cand.exists)\n'
        '}\n'
        'main = ():>void => {\n'
        '    let argv = args()\n'
        '    let nm = if argv.length >? 0 { argv[0] } else { "x" }\n'
        '    guarded_read(p"/tmp" nm)\n'
        '    unguarded_read(p"/tmp" nm)\n'
        '    print("done")\n'
        '}\n',
        encoding='utf-8',
    )
    built = _build(compiler, src, tmp_path / 'b66_ut_bin')
    assert built.returncode == 0, built.stdout + built.stderr
    diag = built.stdout + built.stderr
    # Unguarded read through forward_a/forward_b/Holder must still warn
    assert 'may escape its base' in diag
    # Guarded read inside root.contains(cand) must NOT produce a warning on its line
    warn_lines = [ln for ln in diag.splitlines() if 'may escape its base' in ln]
    assert len(warn_lines) == 1


def test_wave5e_lexer_long_identifiers_and_intern(compiler, tmp_path):
    """Exercises lx_intern_finish 32-bit sl loads, ln==16 extension loop,
    and name_find_raw inline n>8 comparison across 1..32 byte identifiers."""
    src = tmp_path / 'b66_lex.dewy'
    src.write_text(
        '$runtime_checks\n'
        'a = 1\n'
        'ab = 2\n'
        'abcd = 3\n'
        'abcdefgh = 4\n'
        'abcdefghi = 5\n'
        'abcdefghijklmnop = 6\n'
        'abcdefghijklmnopq = 7\n'
        'very_long_identifier_name_over_24_bytes_alpha = 8\n'
        'very_long_identifier_name_over_24_bytes_betaa = 9\n'
        'main = ():>void => {\n'
        '    let s = a + ab + abcd + abcdefgh + abcdefghi + abcdefghijklmnop + abcdefghijklmnopq + very_long_identifier_name_over_24_bytes_alpha + very_long_identifier_name_over_24_bytes_betaa\n'
        '    print("{s}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, src, tmp_path / 'b66_lex_bin', release=False) == '45'
    assert _build_and_run(compiler, src, tmp_path / 'b66_lex_rel', release=True) == '45'
