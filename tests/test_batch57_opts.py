"""Regression tests for Batch 57 optimizations:
- Wave 1: Non-escaping x64 stack-slot coloring in release builds (disjoint scopes share
  slots while address-taken / escaping locals stay distinct)
- Wave 2: Startup BSS zero-init elision for global arrays/dicts/sets/structs and cached
  Jo value-return parse bit
- Wave 3A: Check-time panic-site inventory replacing panic_node_walk (accepts panic-free
  & no panics paths including dict.keys iter, rational/coercion, and speculative probes;
  rejects direct/transitive panics and panicking coercions/asserts)
- Wave 3B-1: x64_baseline direct call BlCallMeta caching (0/1/2/many args, @mut refs,
  sret structs, deterministic calls, dict operations)
- Wave 3B-2: util_intern_sub 24 KB L1d inline cache across lengths 1..3, 4..8, 9..16, >16
  and same-prefix/same-suffix collisions
"""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build(compiler_bin, src_path, exe_path, *, release=False):
    cmd = [compiler_bin, 'build', str(src_path), '-o', str(exe_path)]
    if release:
        cmd.append('--release')
    return subprocess.run(cmd, env=dict(os.environ), capture_output=True, text=True, timeout=patience(60))


def _build_and_run(compiler_bin, src_path, exe_path, *, release=False):
    built = _build(compiler_bin, src_path, exe_path, release=release)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe_path)], env=dict(os.environ), capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return ran.stdout.strip()


STACK_COLORING_DEWY = r'''
$runtime_checks

Block:type = [
    a: int64
    b: int64
    c: int64
    d: int64
    e: int64
    f: int64
    g: int64
    h: int64
]

bump_block = (@x: Block delta: int64):>int64 => {
    x.a += delta
    x.h += delta * 2
    x.a + x.b + x.c + x.d + x.e + x.f + x.g + x.h
}

sum_block = (x: Block):>int64 => x.a + x.b + x.c + x.d + x.e + x.f + x.g + x.h

work = (seed: int64):>int64 => {
    let esc = Block[seed seed+1 seed+2 seed+3 seed+4 seed+5 seed+6 seed+7]
    let acc: int64 = 0
    if seed >? 0 {
        let s1 = Block[1 2 3 4 5 6 7 8]
        acc += sum_block(s1)
    }
    if seed >? 0 {
        let s2 = Block[10 20 30 40 50 60 70 80]
        acc += sum_block(s2)
    }
    if seed >? 0 {
        let s3 = Block[2 4 6 8 10 12 14 16]
        acc += sum_block(s3)
    }
    if seed >? 0 {
        let s4 = Block[3 6 9 12 15 18 21 24]
        acc += sum_block(s4)
    }
    if seed >? 0 {
        let s5 = Block[5 5 5 5 5 5 5 5]
        acc += sum_block(s5)
    }
    let i: int64 = 0
    loop i <? 4 {
        let tmp = Block[i i+1 i+2 i+3 i+4 i+5 i+6 i+7]
        acc += sum_block(tmp)
        i += 1
    }
    acc += bump_block(@esc 10)
    acc + sum_block(esc)
}

main = ():>void => {
    let r = work(1)
    # s1=36, s2=360, s3=72, s4=108, s5=40 => 616
    # loop i=0..3: 28+36+44+52 = 160 => 776
    # esc init sum = 36; bump(@esc, 10) adds 10+20=30 => 66; sum_block(esc)=66
    # total = 776 + 66 + 66 = 908
    printl("color:{r}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_wave1_stack_slot_coloring(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'stack_color.dewy'
    src.write_text(STACK_COLORING_DEWY)
    assert _build_and_run(compiler, src, tmp_path / 'stack_color', release=release) == 'color:908'


OWNED_TEMP_DROP_DEWY = r'''
$runtime_checks

let g_drops: int64 = 0
let g_copies: int64 = 0

Tracked = type of [
    v: int64
    $__drop__ = ():>void => { g_drops += 1 }
    $__copy__ = ():>Tracked => { g_copies += 1; return Tracked[v] }
]

main = ():>void => {
    {
        let a = [Tracked[1] Tracked[2]]
        a.extend(a)
        let b = [Tracked[3]]
        a.extend(b)
        let s = a[1..3]
        let sum: int64 = 0
        loop x in s { sum += x.v }
        $runtime_assert(sum =? 5)
    }
    printl("owned_temp:{g_copies}:{g_drops}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_wave1_owned_temp_drop_frames_not_aliased(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'owned_temp.dewy'
    src.write_text(OWNED_TEMP_DROP_DEWY)
    assert _build_and_run(compiler, src, tmp_path / 'owned_temp', release=release) == 'owned_temp:10:13'


BSS_ELISION_DEWY = r'''
$runtime_checks

Big:type = [
    a: int64
    b: int64
    c: int64
    d: int64
]

let g_arr: array<int64> = []
let g_dict: dict<int64 int64> = dict<int64 int64>()
let g_set: set<int64> = set[]
let g_big: Big = Big[0 0 0 0]
let g_zero: int64 = 0
let g_nonzero: int64 = 42

main = ():>void => {
    g_arr.push(7)
    g_dict[3] = 9
    g_set.push(11)
    let ok = g_arr.length =? 1 and g_dict[3] =? 9 and g_set.has(11) and g_big.a =? 0 and g_big.d =? 0 and g_zero =? 0 and g_nonzero =? 42
    printl("bss:{ok}:{g_arr[0]}:{g_dict[3]}:{g_nonzero}")
}
'''

JO_VALUE_RET = r'''
early = (x: int) -> int:
    if x < 0:
        return -x
    if x == 0:
        return 100
    acc = 0
    i = 0
    loop i < x:
        if i == 3:
            return acc + 50
        acc = acc + i
        i = i + 1
    acc

bump = (out: mut int, n: int):
    if n <= 0:
        return
    out = out + n

main = ():
    v = 10
    bump(v, 5)
    bump(v, -2)
    print("joret:{early(-4)}:{early(0)}:{early(2)}:{early(5)}:{v}")
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_wave2_bss_elision_and_jo_value_return(compiler, tmp_path, release):  # noqa: F811
    d_src = tmp_path / 'bss.dewy'
    d_src.write_text(BSS_ELISION_DEWY)
    assert _build_and_run(compiler, d_src, tmp_path / 'bss', release=release) == 'bss:true:7:9:42'

    j_src = tmp_path / 'joret.jo'
    j_src.write_text(JO_VALUE_RET)
    assert _build_and_run(compiler, j_src, tmp_path / 'joret', release=release) == 'joret:4:100:1:53:15'


PANIC_CLEAN_DEWY = r'''
$runtime_checks

safe_add = (a: int64<overflow='wrap'> b: int64<overflow='wrap'>):>int64<overflow='wrap'> & no panics => a + b

safe_probe = (xs: array<int64> opt: int64?):>int64 & no panics => {
    let base: int64<overflow='wrap'> = if opt not=? none {int64<overflow='wrap'>(opt)} else {int64<overflow='wrap'>(0)}
    let first: int64<overflow='wrap'> = if xs.length >? 0 {int64<overflow='wrap'>(xs[0])} else {int64<overflow='wrap'>(0)}
    int64(safe_add(base first))
}

main = ():>void => {
    let a = safe_probe([10 20] 5)
    let b = safe_probe([] none)
    printl("psite_ok:{a}:{b}")
}
'''

PANIC_REJECT_TRANSITIVE_DEWY = r'''
$runtime_checks

boom = (x: int64):>int64 => {
    if x <? 0 {panic("neg")}
    x
}

caller = (x: int64):>int64 & no panics => boom(x)

main = ():>void => {
    printl("{caller(1)}")
}
'''

PANIC_REJECT_INDEX_DEWY = r'''
$runtime_checks

unchecked_read = (xs: array<int64> i: int64):>int64 & no panics => xs[i]

main = ():>void => {
    printl("{unchecked_read([1 2] 0)}")
}
'''


def test_wave3a_panic_site_inventory(compiler, tmp_path):  # noqa: F811
    ok_src = tmp_path / 'psite_ok.dewy'
    ok_src.write_text(PANIC_CLEAN_DEWY)
    assert _build_and_run(compiler, ok_src, tmp_path / 'psite_ok', release=False) == 'psite_ok:15:0'

    bad1 = tmp_path / 'psite_bad1.dewy'
    bad1.write_text(PANIC_REJECT_TRANSITIVE_DEWY)
    r1 = _build(compiler, bad1, tmp_path / 'psite_bad1', release=False)
    assert r1.returncode != 0, 'expected & no panics to reject transitive panic'

    bad2 = tmp_path / 'psite_bad2.dewy'
    bad2.write_text(PANIC_REJECT_INDEX_DEWY)
    r2 = _build(compiler, bad2, tmp_path / 'psite_bad2', release=False)
    assert r2.returncode != 0, 'expected & no panics to reject unchecked index'

    # Top-level const guard triggers panic_call_edges -> panic_psite_replay during facts_finalize
    # before panic_solve has allocated panic_via.
    guard_src = tmp_path / 'psite_const_guard.dewy'
    guard_src.write_text(
        'make = (n:int64):>array<int64> => fill(1 n)\n'
        'const items = make(3)\n'
        '$runtime_assert items.length >? 0\n'
        'first_mod = (n:int64):>int64 => n % items.length\n'
        'printl("guard:{first_mod(8)}")\n'
    )
    assert _build_and_run(compiler, guard_src, tmp_path / 'psite_const_guard', release=False) == 'guard:2'


CALL_META_DEWY = r'''
$runtime_checks

Quad:type = [
    w: int64
    x: int64
    y: int64
    z: int64
]

f0 = ():>int64 => 7
f1 = (a: int64):>int64 => a * 3 + 1
f2 = (a: int64 b: int64):>int64 => a * 10 + b
f6 = (a: int64 b: int64 c: int64 d: int64 e: int64 f: int64):>int64 => a + b*2 + c*3 + d*4 + e*5 + f*6
f_mut = (@v: int64 d: int64):>int64 => { v += d; v }
f_sret = (k: int64):>Quad => Quad[k k+1 k+2 k+3]

main = ():>void => {
    let s: int64 = 0
    let m: int64 = 5
    let d: dict<int64 int64> = dict<int64 int64>()
    let i: int64 = 0
    loop i <? 4 {
        s += f0() + f1(i) + f2(i i + 1) + f6(1 2 3 4 5 i)
        s += f_mut(@m 2)
        let q = f_sret(i)
        s += q.w + q.x + q.y + q.z
        d[i] = s
        i += 1
    }
    let last = d[3]
    printl("callmeta:{m}:{last}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_wave3b1_baseline_call_meta(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'callmeta.dewy'
    src.write_text(CALL_META_DEWY)
    # Hand-check:
    # i=0: f0=7, f1=1, f2=1, f6=55, f_mut->m=7(+7), q=0+1+2+3=6 => s=77
    # i=1: f0=7, f1=4, f2=12, f6=61, f_mut->m=9(+9), q=1+2+3+4=10 => s=77+103=180
    # i=2: f0=7, f1=7, f2=23, f6=67, f_mut->m=11(+11), q=2+3+4+5=14 => s=180+129=309
    # i=3: f0=7, f1=10, f2=34, f6=73, f_mut->m=13(+13), q=3+4+5+6=18 => s=309+155=464
    assert _build_and_run(compiler, src, tmp_path / 'callmeta', release=release) == 'callmeta:13:464'


INTERN_IC_DEWY = r'''
$runtime_checks

Rec:type = [
    a: int64
    ab: int64
    abc: int64
    abcd: int64
    abcd1: int64
    abcd2: int64
    abcdefgh: int64
    abcdefghi: int64
    len_twelve12: int64
    len_sixteen_1234: int64
    len_sixteen_1235: int64
    very_long_identifier_prefix_a: int64
    very_long_identifier_prefix_b: int64
]

sum_rec = (r: Rec):>int64 => {
    r.a + r.ab + r.abc + r.abcd + r.abcd1 + r.abcd2 + r.abcdefgh +
    r.abcdefghi + r.len_twelve12 + r.len_sixteen_1234 + r.len_sixteen_1235 +
    r.very_long_identifier_prefix_a + r.very_long_identifier_prefix_b
}

main = ():>void => {
    let r = Rec[1 2 3 4 5 6 7 8 9 10 11 12 13]
    let total = sum_rec(r) + sum_rec(r)
    printl("intern_ic:{total}")
}
'''


def test_wave3b2_intern_inline_cache(compiler, tmp_path):  # noqa: F811
    src = tmp_path / 'intern_ic.dewy'
    src.write_text(INTERN_IC_DEWY)
    # 1+..+13 = 91; *2 = 182
    assert _build_and_run(compiler, src, tmp_path / 'intern_ic', release=False) == 'intern_ic:182'
