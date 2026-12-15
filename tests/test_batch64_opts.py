"""Regression tests for Batch 64 optimizations:
- Wave 1 + Wave 4C: direct branch lowering for s ==/!= "lit", s.starts_with("lit"),
  s.ends_with("lit") (n = 0..16), plus boolean if/bool_lit direct branch lowering
- Wave 2A/2B/2C: compact dispatchers for intrinsic_rest, bl_eval_intrinsic, bl_eval_conv,
  fc_call, coerce_slow, and effect_scan_slow
- Wave 3: inline call_decl_checks guard (preserving self-recursion, place-method, and
  bundled call diagnostics) and 64-bit safe-arg bitmask in resolve_fn_call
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


def test_wave1_and_4c_str_lit_branches_and_if_bool_branch(compiler, tmp_path):
    """Direct branch lowering for s ==/!= 'lit', starts_with/ends_with for lengths 0..17
    (borrowed vars and owned temporaries), plus boolean if/bool_lit in branch context."""
    src = tmp_path / 'w1_4c_branch.dewy'
    src.write_text(
        '$runtime_checks\n'
        'from p"@lib/core/str.jo" import (starts_with ends_with)\n'
        'let side_hits:int64 = 0\n'
        'hit = (v:bool):>bool => {\n'
        '    side_hits += 1\n'
        '    v\n'
        '}\n'
        'mk = (a:string b:string):>string => "{a}{b}"\n'
        'check_eq = (s:string):>int64 => {\n'
        '    if s =? "" { return 0 }\n'
        '    if s =? "a" { return 1 }\n'
        '    if s =? "ab" { return 2 }\n'
        '    if s =? "abc" { return 3 }\n'
        '    if s =? "abcd" { return 4 }\n'
        '    if s =? "abcde" { return 5 }\n'
        '    if s =? "abcdef" { return 6 }\n'
        '    if s =? "abcdefg" { return 7 }\n'
        '    if s =? "abcdefgh" { return 8 }\n'
        '    if s =? "abcdefghi" { return 9 }\n'
        '    if s =? "abcdefghij" { return 10 }\n'
        '    if s =? "abcdefghijk" { return 11 }\n'
        '    if s =? "abcdefghijkl" { return 12 }\n'
        '    if s =? "abcdefghijklm" { return 13 }\n'
        '    if s =? "abcdefghijklmn" { return 14 }\n'
        '    if s =? "abcdefghijklmno" { return 15 }\n'
        '    if s =? "abcdefghijklmnop" { return 16 }\n'
        '    if s =? "abcdefghijklmnopq" { return 17 }\n'
        '    -1\n'
        '}\n'
        'check_affix = (s:string):>int64 => {\n'
        '    let score:int64 = 0\n'
        '    if s.startswith("") { score += 1 }\n'
        '    if s.endswith("") { score += 2 }\n'
        '    if s.startswith("a") { score += 4 }\n'
        '    if starts_with(s "abcdefghi") { score += 8 }\n'
        '    if starts_with(s "abcdefghijklmnop") { score += 16 }\n'
        '    if ends_with(s "p") { score += 32 }\n'
        '    if ends_with(s "hijklmnop") { score += 64 }\n'
        '    if ends_with(s "abcdefghijklmnop") { score += 128 }\n'
        '    if not starts_with(s "abcdefghX") { score += 256 }\n'
        '    if not ends_with(s "Xbcdefghijklmnop") { score += 512 }\n'
        '    score\n'
        '}\n'
        'check_ne_and_owned = (p:string q:string):>int64 => {\n'
        '    let r:int64 = 0\n'
        '    if mk(p q) =? "hello_world!" { r += 1 }\n'
        '    if mk(p q) not=? "hello_world?" { r += 2 }\n'
        '    if mk(p q).startswith("hello_wor") { r += 4 }\n'
        '    if mk(p q).endswith("lo_world!") { r += 8 }\n'
        '    if mk(p q) =? "hello_world?" or mk(p q) not=? "wrong_length_1234" { r += 16 }\n'
        '    r\n'
        '}\n'
        'check_if_bool = (c1:bool c2:bool):>int64 => {\n'
        '    let out:int64 = 0\n'
        '    if (if c1 { hit(true) } else { hit(false) }) { out += 1 }\n'
        '    if not (if c2 { hit(false) } else { hit(true) }) { out += 2 }\n'
        '    if (if c1 { if c2 { true } else { false } } else { true }) { out += 4 }\n'
        '    if true { out += 8 }\n'
        '    if not false { out += 16 }\n'
        '    out\n'
        '}\n'
        'main = ():>void => {\n'
        '    let xs:array<string> = ["" "a" "ab" "abc" "abcd" "abcde" "abcdef" "abcdefg" "abcdefgh" "abcdefghi" "abcdefghij" "abcdefghijk" "abcdefghijkl" "abcdefghijklm" "abcdefghijklmn" "abcdefghijklmno" "abcdefghijklmnop" "abcdefghijklmnopq" "abcdefghX" "Xbcdefghijklmnop" "abcdefghijklmnoX" "abcdefghXijklmno"]\n'
        '    let sum_eq:int64 = 0\n'
        '    loop s in xs { sum_eq += check_eq(s) }\n'
        '    let a1 = check_affix("abcdefghijklmnop")\n'
        '    let a2 = check_affix("abcdefghX")\n'
        '    let a3 = check_affix("Xbcdefghijklmnop")\n'
        '    let a4 = check_affix("short")\n'
        '    let o1 = check_ne_and_owned("hello_" "world!")\n'
        '    let b1 = check_if_bool(true true)\n'
        '    let b2 = check_if_bool(true false)\n'
        '    let b3 = check_if_bool(false false)\n'
        '    print("{sum_eq} {a1} {a2} {a3} {a4} {o1} {b1} {b2} {b3} {side_hits}")\n'
        '}\n',
        encoding='utf-8',
    )
    # sum_eq: 0..17 sum = 153, plus four -1s = 149
    # a1 ("abcdefghijklmnop"): 1+2+4+8+16+32+64+128+256+512 = 1023
    # a2 ("abcdefghX"): 1+2+4+512 = 519 (starts_with("abcdefghX") is true so no +256)
    # a3 ("Xbcdefghijklmnop"): 1+2+32+64+256 = 355 (ends_with("Xbcdefghijklmnop") is true so no +512)
    # a4 ("short"): 1+2+256+512 = 771
    # o1: 1+2+4+8+16 = 31
    # b1(T,T): 1+2+4+8+16 = 31; b2(T,F): 1+0+0+8+16 = 25; b3(F,F): 0+0+4+8+16 = 28; side_hits = 6
    expected = '149 1023 519 355 771 31 31 25 28 6'
    assert _build_and_run(compiler, src, tmp_path / 'w1_4c_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w1_4c_rel', release=True) == expected


def test_wave2_dispatchers_intrinsics_conv_coerce_facts_effects(compiler, tmp_path):
    """Exercises compact dispatchers in intrinsic_rest, bl_eval_intrinsic, bl_eval_conv,
    fc_call, coerce_slow, and effect_scan_slow."""
    src = tmp_path / 'w2_disp.dewy'
    src.write_text(
        '$runtime_checks\n'
        'Tag:type = \'alpha\' | \'beta\' | \'gamma\'\n'
        'Box:type = [x:int64 y:int64]\n'
        'apply = (f:<(int64):>int64> v:int64):>int64 => f(v)\n'
        'maybe_inc = (v:int64?):>int64? => {\n'
        '    if v =? none { return none }\n'
        '    (v ?? 0) + 1\n'
        '}\n'
        'checked_idx = (xs:array<int64> i:int64):>int64 => {\n'
        '    if i >=? 0 and i <? xs.length { xs[i] } else { -1 }\n'
        '}\n'
        'main = ():>void => {\n'
        '    let sz = size_of<Box>\n'
        '    let al = align_of<Box>\n'
        '    let f:float64 = float64(42) + 0.5\n'
        '    let i = int64(f)\n'
        '    let u = uint32<overflow=\'wrap\'>(i)\n'
        '    let m = min(max(i 10) 100)\n'
        '    let fixed:array<int64> = [1 2 3]\n'
        '    let dyn:array<int64> = [10 20 30]\n'
        '    let o0:int32? = int32(41)\n'
        '    let o1:int64? = maybe_inc(o0)\n'
        '    let o2:int64? = maybe_inc(none)\n'
        '    let cb = apply((n:int64):>int64 => n * 2  21)\n'
        '    let b = Box[x=fixed[1] y=checked_idx(dyn 2)]\n'
        '    let t:Tag = \'beta\'\n'
        '    let tv:int64 = match t { <\'alpha\'> => 1 <\'beta\'> => 2 <\'gamma\'> => 3 }\n'
        '    let o1v = o1 ?? 0\n'
        '    let o2v = o2 ?? -1\n'
        '    print("{sz} {al} {i} {int64(u)} {m} {cb} {b.x} {b.y} {tv} {o1v} {o2v}")\n'
        '}\n',
        encoding='utf-8',
    )
    expected = '16 8 42 42 42 42 2 30 2 42 -1'
    assert _build_and_run(compiler, src, tmp_path / 'w2_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w2_rel', release=True) == expected


def test_wave3_call_decl_checks_guard_preserves_diagnostics(compiler, tmp_path):
    """Inline call_decl_checks fast guard must still catch unconditional self-recursion
    and place-method misuse via locks.dewy."""
    self_rec = tmp_path / 'self_rec.dewy'
    self_rec.write_text(
        'spin = (s:string):>string => spin(s)\n'
        'main = ():>void => { print(spin("hi")) }\n',
        encoding='utf-8',
    )
    res = _build(compiler, self_rec, tmp_path / 'self_rec_bin')
    assert res.returncode != 0, 'unconditional self-recursion must still fail'
    assert 'spin' in (res.stdout + res.stderr)

    # Place method (locks.dewy) called without @(...) must still fail even after fast guard
    bad_lock = tmp_path / 'bad_lock.dewy'
    bad_lock.write_text(
        '$runtime_checks\n'
        'main = ():>void => {\n'
        '    let m = Mutex(int64(1))\n'
        '    let g = m.lock()\n'
        '    print("{g}")\n'
        '}\n',
        encoding='utf-8',
    )
    res_lock = _build(compiler, bad_lock, tmp_path / 'bad_lock_bin')
    assert res_lock.returncode != 0, 'calling place method lock() without @ must still fail'

    # Normal recursion with a base case must still compile and run cleanly
    ok_rec = tmp_path / 'ok_rec.dewy'
    ok_rec.write_text(
        '$runtime_checks\n'
        'fact = (n:int64):>int64 => {\n'
        '    if n <=? 1 { return 1 }\n'
        '    n * fact(n - 1)\n'
        '}\n'
        'main = ():>void => { print("{fact(6)}") }\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, ok_rec, tmp_path / 'ok_rec_dbg', release=False) == '720'
    assert _build_and_run(compiler, ok_rec, tmp_path / 'ok_rec_rel', release=True) == '720'
