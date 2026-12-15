"""Regression tests for Batch 59 optimizations:
- Wave 1: THP-sized `x_code`/`line_rows`, 2-slot `rs_hint` source preloading and
  `ENOENT`/`EACCES` fallback in `fs_file_exists`, guarded timing syscalls
- Wave 2: Targeted `demanded`/`pn_seen`/`ml_slots` invalidation on deferred prelude
  loads (`cs_invalidate_deferred`) and 2x direct-mapped intern caches (`lx_ic`/`dx_ic`/`ui_ic`)
- Wave 3: Release RA `RAX` call-result allocation, straight-line back-to-back call
  save deferral, and adjacent 8-byte `LOC_SLOT` store-to-load forwarding + CFG invalidation
- Wave 4: Built-in primitive type fast path (`tb_prim_hi`), leaf `rd_mk_*`/`pe_mk_*` and
  3-token Dewy field/binary/boolean fast paths, and `uint16` call fast mask with intrinsic
  bit, member fast paths, and inline `call_by_name` lookup
"""
import os
import stat
import subprocess

import pytest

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


WAVE3_RA_SLOT_DEWY = r'''
$runtime_checks

let g_acc: int64 = 0

Box2: type = [
    a: int64 = 0
    b: int64 = 0
    c: int64 = 0
]

f1 = (x: int64):>int64 => {
    g_acc += 1
    (x * 5 + 7) xor (g_acc & 31)
}

f2 = (x: int64 y: int64):>int64 => {
    g_acc += 2
    (x * 3 - y) + (g_acc & 15)
}

f3 = (x: int64 y: int64 z: int64):>int64 => {
    g_acc += 3
    x + y * 2 + z * 3 + (g_acc & 7)
}

pred_even = (x: int64):>bool => {
    g_acc += 1
    (x & 1) =? 0
}

# 1. RAX call-result fusion across ret, if_, brif, mov, store, icmp(fits32) + indirect calls
test_rax_fusion = (x: int64 y: int64):>int64 => {
    let cb: <(int64):>int64> = @f1
    let sum: int64 = 0
    if pred_even(x) { sum += 1 }
    if not pred_even(y) { sum += 2 }
    if f1(x) =? 22 { sum += 4 }
    if f1(x) <? 1000 { sum += 8 }
    if f1(x) >=? -500 { sum += 16 }
    if cb(y) >? 0 { sum += 32 }
    let b = Box2()
    b.a = f1(x + 1)
    b.b = cb(y + 1)
    b.c = f2(b.a b.b)
    let m: int64 = f1(x + y)
    sum + b.a + b.b + b.c + m
}

# 2. Back-to-back call save deferral across straight-line calls + call1 result crossing call2
test_b2b_defer = (a: int64 b: int64 c: int64 d: int64):>int64 => {
    let v0 = a + 11
    let v1 = b + 22
    let v2 = c + 33
    let v3 = d + 44
    let r1 = f1(v0)
    let r2 = f2(v1 v2)
    let r3 = f3(v0 v2 v3)
    let r4 = f1(r1 + v1)
    let r5 = f2(r2 + r3 v3)
    let r6 = f3(r4 r5 r1)
    r6 + v0 + v1 + v2 + v3 + r2 + r3
}

mutate_box = (@box: Box2):>void => {
    box.a = 888
}

# 3. LOC_SLOT store-to-load forwarding + CFG merge/branch/loop invalidation
test_slot_forwarding = (n: int64 flag: bool):>int64 => {
    let s = Box2(a = n + 1 b = n + 2 c = n + 3)
    let t0 = s.a + s.b
    s.a = t0 * 2
    let t1 = s.a
    if flag {
        s.a = t1 + 100
    } else {
        s.a = t1 - 50
    }
    # Must NOT forward stale pre-branch register across if/else merge!
    let after_branch = s.a
    let k: int64 = 0
    loop k <? 4 {
        let cur = s.b
        s.b = cur + k + 1
        if (k & 1) =? 0 {
            s.c = s.c + s.b
        } else {
            s.c = s.c - 1
        }
        k += 1
    }
    # Call-mutated slot must NOT forward stale cached register
    s.a = 777
    mutate_box(@s)
    let after_mut = s.a
    t1 + after_branch + s.b + s.c + after_mut
}

main = ():>void => {
    let r1 = test_rax_fusion(10 15)
    let r2 = test_b2b_defer(3 7 11 19)
    let r3 = test_slot_forwarding(5 true)
    let r4 = test_slot_forwarding(5 false)
    print("{r1} {r2} {r3} {r4} {g_acc}")
}
'''


WAVE4_READER_CALL_DEWY = r'''
$runtime_checks

Pair: type = [
    left: int64 = 0
    right: int64 = 0
]

wrap_pair = (a: int64 b: int64):>Pair => Pair(a b)
sum_pair = (@self: Pair):>int64 => self.left + self.right
add_to = (@self: Pair k: int64):>int64 => {
    self.left += k
    self.right += k * 2
    self.left + self.right
}

Mode: type = 'fast' | 'safe' | 'tiny'

mode_score = (m: Mode):>int64 => {
    match m {
        <'fast'> => 10
        <'safe'> => 20
        <'tiny'> => 30
    }
}

shadow_target = (x: int64):>int64 => x + 100

# Exercise 1..8, 9..16, >16 identifiers + 3-token field/binary/cmp/bool/juxt forms + call fast mask
test_reader_and_calls = (n: int64):>int64 => {
    let short1: int64 = n + 1
    let medium_ident9: int64 = short1 * 2
    let very_long_identifier_name_over_16: int64 = medium_ident9 - 3
    let acc: int64 = 0
    # Plain 3-token comparisons including inverted (not=?) and chained (a <? b <? c)
    if short1 =? 6 { acc += 1 }
    if short1 not=? 7 { acc += 2 }
    if short1 <? medium_ident9 and medium_ident9 >? short1 { acc += 4 }
    if 0 <? short1 <? medium_ident9 <? 100 { acc += 8 }
    if (short1 <=? 6) xor (short1 >=? 99) { acc += 16 }
    if true and not false { acc += 32 }
    # Underscore and 0d literals
    let u = 1_000 + 2_000
    let d = 0d10 + 5
    # Unary minus spacing vs binary minus
    let neg_v = -short1
    let sub_v = medium_ident9 - short1
    # Field access (a.b), nested field, method call (a.b(x)), .len
    let p = wrap_pair(short1 sub_v)
    let s0 = p.left + p.right
    let s1 = p.sum_pair
    let s2 = p.add_to(3)
    let arr: array<int64> = [1 2 3]
    arr.push(4)
    let alen = arr.length
    let popped = arr.pop()
    # String literal set (disables cd_fast_member_ok cleanly)
    let m: Mode = 'safe'
    let ms = mode_score(m)
    # Local callable shadowing module function
    let local_fn: <(int64):>int64> = (z: int64):>int64 => z * 10
    let s_mod = shadow_target(5)
    let shadow_target = @local_fn
    let s_loc = shadow_target(5)
    # Built-in primitive + compound + refined locals
    let u8v: uint8 = uint8(7)
    let f64v: float64 = 2.5
    let sv: string = "hello"
    let slen = (sv as array<uint8>).length
    acc + u + d + neg_v + s0 + s1 + s2 + alen + popped + ms + s_mod + s_loc + int64(u8v) + int64(f64v) + slen + very_long_identifier_name_over_16
}

main = ():>void => {
    print("{test_reader_and_calls(5)}")
}
'''


def test_wave1_preload_hint_and_missing_or_unreadable_import(compiler, tmp_path):
    """2-slot rs_hint preserves main source across math_int.jo preload; missing/unreadable imports fail cleanly."""
    helper = tmp_path / 'helper.dewy'
    helper.write_text('$runtime_checks\nadd_one = (x: int64):>int64 => x + 1\n', encoding='utf-8')
    main_ok = tmp_path / 'main_ok.dewy'
    main_ok.write_text(
        '$runtime_checks\n'
        'from p"helper.dewy" import (add_one)\n'
        'main = ():>void => {\n'
        '    let x: int64 = add_one(41)\n'
        '    print("{x}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, main_ok, tmp_path / 'main_ok') == '42'

    # Missing import produces a clean diagnostic
    main_missing = tmp_path / 'main_missing.dewy'
    main_missing.write_text(
        'from p"does_not_exist_b59.dewy" import (foo)\n'
        'main = ():>void => { foo() }\n',
        encoding='utf-8',
    )
    res_missing = _build(compiler, main_missing, tmp_path / 'main_missing')
    assert res_missing.returncode != 0
    assert 'does_not_exist_b59.dewy' in (res_missing.stdout + res_missing.stderr)

    # Unreadable file (EACCES) must not be misclassified as missing if non-root
    if os.geteuid() != 0:
        unreadable = tmp_path / 'secret_mod.dewy'
        unreadable.write_text('foo = ():>int64 => 1\n', encoding='utf-8')
        os.chmod(unreadable, 0)
        try:
            main_unreadable = tmp_path / 'main_unreadable.dewy'
            main_unreadable.write_text(
                'from p"secret_mod.dewy" import (foo)\n'
                'main = ():>void => { print("{foo()}") }\n',
                encoding='utf-8',
            )
            res_unreadable = _build(compiler, main_unreadable, tmp_path / 'main_unreadable')
            assert res_unreadable.returncode != 0
        finally:
            os.chmod(unreadable, stat.S_IRUSR | stat.S_IWUSR)


def test_wave2_deferred_prelude_and_intern_caches(compiler, tmp_path):
    """Deferred std imports + targeted demanded/pn_seen invalidation + 2x lx_ic/dx_ic/ui_ic."""
    jo_mod = tmp_path / 'jo_helper.jo'
    jo_mod.write_text(
        'jo_short = (x: int) -> int: x + 3\n'
        'jo_medium_len12 = (x: int) -> int: jo_short(x) * 2\n'
        'jo_very_long_identifier_over_16 = (x: int) -> int: jo_medium_len12(x) + 5\n',
        encoding='utf-8',
    )
    src = tmp_path / 'wave2.dewy'
    src.write_text(
        '$runtime_checks\n'
        'from p"jo_helper.jo" import (jo_very_long_identifier_over_16)\n'
        'from p"@lib/core/str.jo" import (trim)\n'
        'main = ():>void => {\n'
        '    let a = jo_very_long_identifier_over_16(10)\n'
        '    let b = abs(-7) + min(4 9) + max(2 8)\n'
        '    let s = trim("  dewy  ")\n'
        '    print("{a} {b} {s}")\n'
        '}\n',
        encoding='utf-8',
    )
    out_dbg = _build_and_run(compiler, src, tmp_path / 'wave2_dbg', release=False)
    out_rel = _build_and_run(compiler, src, tmp_path / 'wave2_rel', release=True)
    assert out_dbg == '31 19 dewy'
    assert out_rel == out_dbg


def test_wave3_ra_defer_and_slot_forwarding_parity(compiler, tmp_path):
    """Release RAX call-result RA, back-to-back call save deferral, and LOC_SLOT forwarding."""
    src = tmp_path / 'wave3.dewy'
    src.write_text(WAVE3_RA_SLOT_DEWY, encoding='utf-8')
    out_dbg = _build_and_run(compiler, src, tmp_path / 'wave3_dbg', release=False)
    out_rel = _build_and_run(compiler, src, tmp_path / 'wave3_rel', release=True)
    out_noavx = _build_and_run(
        compiler, src, tmp_path / 'wave3_noavx', release=True, extra_env={'DEWY_NO_AVX': '1'}
    )
    assert out_rel == out_dbg
    assert out_noavx == out_dbg


def test_wave4_prim_types_reader_and_call_mask_parity(compiler, tmp_path):
    """Primitive type fast path, 3-token Dewy reader fast paths, and uint16 call fast mask."""
    src = tmp_path / 'wave4.dewy'
    src.write_text(WAVE4_READER_CALL_DEWY, encoding='utf-8')
    out_dbg = _build_and_run(compiler, src, tmp_path / 'wave4_dbg', release=False)
    out_rel = _build_and_run(compiler, src, tmp_path / 'wave4_rel', release=True)
    assert out_rel == out_dbg
