"""Regression tests for Batch 60 optimizations:
- Wave 1: .rodata fixed startup tables, lazy DET_CALLS, empty FK_INIT skipping,
  zero-spill indexed daddr/gaddr
- Wave 2: Band-0 warm helper promotion (e.g. __arr_push_slot)
- Wave 3: SSE2 findbyte(6) 16B space-run counter in Jo and Dewy lexers (with and
  without AVX/SSE fallback via DEWY_NO_AVX=1)
- Wave 4A: xl_finish / xe_binary fast paths (prim/exact/cast/conv/call/mul)
- Wave 5B: O(1) dense-array prelude_sym, lazy prelude_ensure_dict, cached
  prelude_merge_decls insertion order
- Wave 6AB: Outlined demand_prelude_dunder_slow + demanded_grow, tracked
  ast_indirect_fns replacing full-AST scan in copies_parameters
- Wave 6E/6F/6G: Direct batch-allocated call/index/stmt/param/block fast paths
  in Jo parser and Dewy reader
"""
import os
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


def test_wave1_rodata_empty_init_and_version(compiler, tmp_path):
    """Startup --version works; multi-module empty/const/runtime inits and pure checks stay exact."""
    ver = subprocess.run([compiler, '--version'], capture_output=True, text=True, timeout=patience(30))
    assert ver.returncode == 0, ver.stdout + ver.stderr
    assert ver.stdout.strip() != ''

    # Module with only pure const/zero globals -> empty FK_INIT skipped
    mod_empty = tmp_path / 'mod_empty.dewy'
    mod_empty.write_text(
        '$runtime_checks\n'
        'const TABLE: array<int64 length=4> = [3 7 11 19]\n'
        'let g_zero: int64 = 0\n'
        'pick = (i: int64):>int64 => TABLE[i & 3] + g_zero\n',
        encoding='utf-8',
    )
    # Module with runtime init
    mod_init = tmp_path / 'mod_init.dewy'
    mod_init.write_text(
        '$runtime_checks\n'
        'from p"mod_empty.dewy" import (pick)\n'
        'seed_val = ():>int64 => pick(2) * 3\n'
        'let g_seeded: int64 = seed_val()\n'
        'get_seeded = ():>int64 => g_seeded\n',
        encoding='utf-8',
    )
    main_src = tmp_path / 'main_w1.dewy'
    main_src.write_text(
        '$runtime_checks\n'
        'from p"mod_empty.dewy" import (pick)\n'
        'from p"mod_init.dewy" import (get_seeded)\n'
        'main = ():>void => {\n'
        '    let xs: array<int64> = []\n'
        '    let i: int64 = 0\n'
        '    loop i <? 64 {\n'
        '        xs.push(pick(i) + i)\n'
        '        i += 1\n'
        '    }\n'
        '    print("{get_seeded()} {xs[0]} {xs[63]} {xs.length}")\n'
        '}\n',
        encoding='utf-8',
    )
    out_dbg = _build_and_run(compiler, main_src, tmp_path / 'w1_dbg', release=False)
    out_rel = _build_and_run(compiler, main_src, tmp_path / 'w1_rel', release=True)
    assert out_dbg == '33 3 82 64'
    assert out_rel == out_dbg


def test_wave3_space_runs_jo_and_dewy_with_and_without_avx(compiler, tmp_path):
    """SSE2 findbyte(6) space-run lexer handles 0..64 spaces, tabs, and mixed whitespace in .dewy and .jo."""
    # Dewy program with explicit 0, 1, 7, 15, 16, 17, 31, 32, 33, 48, 64-space runs
    lines = ['$runtime_checks', 'main = ():>void => {', '    let acc: int64 = 0']
    for n in (0, 1, 7, 15, 16, 17, 31, 32, 33, 48, 64):
        pad = ' ' * n
        lines.append(f'{pad}acc += {n + 1}{pad}')
    # Mixed spaces and tabs
    lines.append('    \t  acc += 100')
    lines.append('    print("{acc}")')
    lines.append('}')
    dewy_src = tmp_path / 'spaces.dewy'
    dewy_src.write_text('\n'.join(lines) + '\n', encoding='utf-8')

    # Expected: sum(n+1 for n in (0,1,7,15,16,17,31,32,33,48,64)) + 100 = 275 + 100 = 375
    expected_dewy = str(sum(n + 1 for n in (0, 1, 7, 15, 16, 17, 31, 32, 33, 48, 64)) + 100)
    assert _build_and_run(compiler, dewy_src, tmp_path / 'spaces_dewy_avx') == expected_dewy
    assert _build_and_run(
        compiler, dewy_src, tmp_path / 'spaces_dewy_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected_dewy

    # Jo program with deep/wide indentation levels (4, 8, 12, 16, 20, 24, 32 spaces) and wide inline gaps
    jo_src = tmp_path / 'spaces.jo'
    jo_src.write_text(
        'f = (x: int) -> int:\n'
        '    acc = x\n'
        '    if acc > 0:\n'
        '        if acc > 1:\n'
        '            if acc > 2:\n'
        '                if acc > 3:\n'
        '                    if acc > 4:\n'
        '                                acc += ' + (' ' * 33) + '17\n'
        '                                acc += ' + (' ' * 16) + '15\n'
        '                                acc += ' + (' ' * 15) + '16\n'
        '    return acc\n'
        'main = ():\n'
        '    print(f(10))\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, jo_src, tmp_path / 'spaces_jo_avx') == '58'
    assert _build_and_run(
        compiler, jo_src, tmp_path / 'spaces_jo_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == '58'


WAVE4A_EXPR_DEWY = r'''
$runtime_checks

inc = (x: int64):>int64 => x + 1
mul2 = (x: int64):>int64 => x * 2

main = ():>void => {
    let a: int64 = 7
    let b: int64 = 13
    let u: uint64 = uint64(9)
    let f: float64 = 2.5
    # Exercise xl_finish + xe_binary fast paths: cast, conv, call, *, +, -, exact ints
    let r1: int64 = int64(u) * a + inc(b) * 3 - mul2(a)
    let r2: uint64 = u * uint64(4) + uint64(inc(5))
    let r3: float64 = f * 4.0 + float64(a) - 1.5
    let r4: int64 = (a + b) * (b - a)
    print("{r1} {r2} {int64(r3)} {r4}")
}
'''


def test_wave4a_expr_binary_fast_paths(compiler, tmp_path):
    """Wave 4A xl_finish and xe_binary fast paths match across debug and release."""
    src = tmp_path / 'w4a.dewy'
    src.write_text(WAVE4A_EXPR_DEWY, encoding='utf-8')
    # r1 = 9*7 + 14*3 - 14 = 63 + 42 - 14 = 91
    # r2 = 36 + 6 = 42
    # r3 = 10.0 + 7.0 - 1.5 = 15.5 -> 15
    # r4 = 20 * 6 = 120
    assert _build_and_run(compiler, src, tmp_path / 'w4a_dbg', release=False) == '91 42 15 120'
    assert _build_and_run(compiler, src, tmp_path / 'w4a_rel', release=True) == '91 42 15 120'


def test_wave5b_prelude_sym_and_lazy_error_hint(compiler, tmp_path):
    """Wave 5B dense prelude_sym and lazy prelude_ensure_dict work on both valid builds and error hints."""
    # Error path with a typo near a prelude symbol exercises lazy prelude_ensure_dict
    bad = tmp_path / 'bad_prelude.dewy'
    bad.write_text(
        'main = ():>void => {\n'
        '    let x = prnit("hi")\n'
        '}\n',
        encoding='utf-8',
    )
    res = _build(compiler, bad, tmp_path / 'bad_prelude')
    assert res.returncode != 0
    combined = res.stdout + res.stderr
    assert 'prnit' in combined

    # Valid multi-prelude usage (string interpolation, math, array/dict)
    good = tmp_path / 'good_prelude.dewy'
    good.write_text(
        '$runtime_checks\n'
        'main = ():>void => {\n'
        '    let m: dict<string int64> = dict<string int64>()\n'
        '    m["alpha"] = 10\n'
        '    m["beta"] = 25\n'
        '    let s = "sum={m[\"alpha\"] + m[\"beta\"]}"\n'
        '    print("{s} {abs(-9)}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, good, tmp_path / 'good_prelude') == 'sum=35 9'


WAVE6AB_COPIES_DEWY = r'''
$runtime_checks

Item: type = [
    vals: array<int64> = []
]

take_item = (it: Item k: int64):>int64 => {
    it.vals.length + k
}

apply_fn = (fn: <(Item int64):>int64> it: Item):>int64 => {
    fn(it 5)
}

main = ():>void => {
    let it = Item(vals = [1 2 3])
    let r1 = take_item(it 1)
    let r2 = apply_fn(@take_item it)
    let partial_fn: <(int64):>int64> = @take_item(it)
    let r3 = partial_fn(7)
    print("{r1} {r2} {r3} {it.vals.length}")
}
'''


def test_wave6ab_dunder_and_indirect_fn_tracking(compiler, tmp_path):
    """Wave 6AB demand_prelude_dunder_slow and ast_indirect_fns tracking handle fnrefs and partials."""
    src = tmp_path / 'w6ab.dewy'
    src.write_text(WAVE6AB_COPIES_DEWY, encoding='utf-8')
    assert _build_and_run(compiler, src, tmp_path / 'w6ab_dbg', release=False) == '4 8 10 3'
    assert _build_and_run(compiler, src, tmp_path / 'w6ab_rel', release=True) == '4 8 10 3'


WAVE6_DEWY_SURFACE = r'''
$runtime_checks

Counter: type = [
    n: int64 = 0
]

zero = ():>int64 => 11
one = (x: int64):>int64 => x * 3
two = (x: int64 y: int64):>int64 => x * 10 + y
test = (x: int64):>int64 => x + 7
named_fn = (a: int64 b: int64 = 4):>int64 => a * 100 + b
bump0 = (@self: Counter):>int64 => {
    self.n += 1
    self.n
}
bump1 = (@self: Counter k: int64):>int64 => {
    self.n += k
    self.n
}
bump2 = (@self: Counter a: int64 b: int64):>int64 => {
    self.n += a + b
    self.n
}

main = ():>void => {
    let x: int64 = 4
    let y: int64 = 5
    # 0/1/2-arg direct calls (idents & single-digit ints), kw_test ident, named arg
    let c0 = zero()
    let c1 = one(x)
    let c1i = one(6)
    let c2 = two(x y)
    let c2i = two(2 9)
    let ct = test(x)
    let cn = named_fn(a = 3 b = 8)
    # Index fast path: ident, int literal, end keyword fallback, set[...] fallback
    let arr: array<int64> = [10 20 30 40 50]
    let i: int64 = 2
    let idx_i = arr[i]
    let idx_0 = arr[0]
    let idx_end = arr[end]
    let s = set[1 2 2 3]
    # Method calls through rd_dc_expr_slow <3>: 0/1/2 args
    let ctr = Counter(n = 1)
    let m0 = ctr.bump0()
    let m1 = ctr.bump1(4)
    let m2 = ctr.bump2(x 3)
    # Empty parens followed by continuation
    let c0_plus = zero() + 2
    print("{c0} {c1} {c1i} {c2} {c2i} {ct} {cn} {idx_i} {idx_0} {idx_end} {s.length} {m0} {m1} {m2} {c0_plus}")
}
'''


WAVE6_JO_SURFACE = r'''
struct Acc:
    n: int

zero = () -> int:
    return 11

one = (x: int) -> int:
    if x < 0: return 0
    return x

two = (x: int, y: int) -> int:
    a: int = x
    b: int
    b = y
    a += 2
    b -= 1
    return a * 10 + b

pair_ret = (x: int) -> (int, int):
    return x, 9

bump = (mut self: Acc, k: int) -> int:
    self.n += k
    return self.n

main = ():
    x = 4
    y = 5
    _ = zero()
    c0 = zero()
    c1 = one(x)
    c1i = one(6)
    c2 = two(x, y)
    c2i = two(2, 9)
    xs = [10, 20, 30, 40]
    i = 2
    xi = xs[i]
    x0 = xs[0]
    xe = xs[end]
    p, q = pair_ret(3)
    acc = Acc(n = 1)
    m1 = acc.bump(4)
    m2 = acc.bump(x)
    if x > 0: x += 1; y += 2
    print("{c0} {c1} {c1i} {c2} {c2i} {xi} {x0} {xe} {p} {q} {m1} {m2} {x} {y}")
'''


def test_wave6efg_dewy_and_jo_parser_fast_paths(compiler, tmp_path):
    """Waves 6E/6F/6G direct call/index/stmt/param/block fast paths in Dewy and Jo."""
    dsrc = tmp_path / 'w6_dewy.dewy'
    dsrc.write_text(WAVE6_DEWY_SURFACE, encoding='utf-8')
    expected_dewy = '11 12 18 45 29 11 308 30 10 50 3 2 6 13 13'
    assert _build_and_run(compiler, dsrc, tmp_path / 'w6_dewy_dbg', release=False) == expected_dewy
    assert _build_and_run(compiler, dsrc, tmp_path / 'w6_dewy_rel', release=True) == expected_dewy

    jsrc = tmp_path / 'w6_jo.jo'
    jsrc.write_text(WAVE6_JO_SURFACE, encoding='utf-8')
    # two(4,5): a=6, b=4 -> 64; two(2,9): a=4, b=8 -> 48
    expected_jo = '11 4 6 64 48 30 10 40 3 9 5 9 5 7'
    assert _build_and_run(compiler, jsrc, tmp_path / 'w6_jo_dbg', release=False) == expected_jo
    assert _build_and_run(compiler, jsrc, tmp_path / 'w6_jo_rel', release=True) == expected_jo
