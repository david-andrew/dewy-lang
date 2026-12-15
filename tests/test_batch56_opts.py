"""Regression tests for Batch 56 optimizations:
- SSE2 16-byte branchless identifier scanning (findbyte imm=4/5) and .rodata dx_fast_tbl
  for both .dewy and .jo lexers, across lengths 1..37, standalone 'r', raw strings r"..."/r'...',
  UTF-8 identifiers, debug + release, and DEWY_NO_AVX=1
- O(1) function/lambda-exit local Sym reclamation (sym_reclaim) with nested closures,
  polymorphic captures, and narrowed alias locals
- uint8 es_seen / es_fn_stamp in effect_scan across the 255 -> 0 stamp wrap (>260 functions)
- 40-byte Local layout with demand-driven side tables (outer, env_off, wloop, vreg, soa)
"""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler_bin, src_path, exe_path, *, release=False, no_avx=False):
    cmd = [compiler_bin, 'build', str(src_path), '-o', str(exe_path)]
    if release:
        cmd.append('--release')
    env = dict(os.environ)
    if no_avx:
        env['DEWY_NO_AVX'] = '1'
    built = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe_path)], env=env, capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return ran.stdout.strip()


def _make_ident_dewy():
    # Cover lengths 1..37, standalone `r`, raw string `r"..."`, boundary chars, and repeat hits.
    names = []
    for n in range(1, 38):
        if n == 1:
            nm = 'r'
        elif n == 2:
            nm = 'r1'
        elif n == 8:
            nm = 'aB09_zZ8'
        elif n == 9:
            nm = 'aB09_zZ9x'
        elif n == 15:
            nm = 'id_len_15_abcde'
        elif n == 16:
            nm = 'id_len_16_abcdef'
        elif n == 17:
            nm = 'id_len_17_abcdefg'
        elif n == 32:
            nm = 'id_len_32_0123456789_ABCDEFGHIJK'
        else:
            nm = ('v' + '0123456789_AaZz' * 4)[:n]
        names.append((n, nm))
    lines = ['$runtime_checks', 'main = ():>void => {']
    for n, nm in names:
        lines.append(f'    let {nm}: int64 = {n}')
    lines.append('    let raw = r"a\\nb"')
    lines.append('    let s: int64 = 0')
    # Reference every identifier twice so both miss and cache-hit paths run.
    for _, nm in names:
        lines.append(f'    s += {nm} + {nm}')
    expected = sum(n * 2 for n, _ in names)
    lines.append(f'    let ok = s =? {expected} and r =? 1 and raw.length =? 4')
    lines.append('    printl("dewy_ident:{ok}:{s}")')
    lines.append('}')
    return '\n'.join(lines) + '\n', f'dewy_ident:true:{expected}'


def _make_ident_jo():
    # Cover .jo lexer SSE2 scanner (imm=5): lengths 1..37, standalone r, r"..." / r'...', UTF-8 idents.
    names = []
    for n in range(1, 38):
        if n == 1:
            nm = 'r'
        elif n == 8:
            nm = 'aB09_zZ8'
        elif n == 16:
            nm = 'id_len_16_abcdef'
        elif n == 17:
            nm = 'id_len_17_abcdefg'
        else:
            nm = ('v' + '0123456789_AaZz' * 4)[:n]
        names.append((n, nm))
    lines = ['main = ():']
    for n, nm in names:
        lines.append(f'    {nm} = {n}')
    lines.append('    café = 100')
    lines.append('    αβγδεζηθικλμνξοπρ = 200')
    lines.append('    raw1 = r"a\\nb"')
    lines.append("    raw2 = r'c\\td'")
    lines.append('    s = café + αβγδεζηθικλμνξοπρ')
    for _, nm in names:
        lines.append(f'    s = s + {nm} + {nm}')
    expected = 300 + sum(n * 2 for n, _ in names)
    lines.append(f'    ok = s == {expected} and r == 1 and raw1.len() == 4 and raw2.len() == 4')
    lines.append('    print("jo_ident:{ok}:{s}")')
    return '\n'.join(lines) + '\n', f'jo_ident:true:{expected}'


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
@pytest.mark.parametrize('no_avx', [False, True], ids=['avx', 'noavx'])
def test_sse2_ident_scanner_dewy_and_jo(compiler, tmp_path, release, no_avx):  # noqa: F811
    d_src, d_exp = _make_ident_dewy()
    d_file = tmp_path / 'ident_dewy.dewy'
    d_file.write_text(d_src)
    assert _build_and_run(compiler, d_file, tmp_path / 'ident_dewy', release=release, no_avx=no_avx) == d_exp

    j_src, j_exp = _make_ident_jo()
    j_file = tmp_path / 'ident_jo.jo'
    j_file.write_text(j_src)
    assert _build_and_run(compiler, j_file, tmp_path / 'ident_jo', release=release, no_avx=no_avx) == j_exp


SYM_RECLAIM_AND_LOCAL_COLD_DEWY = r'''
$runtime_checks

apply = (f: <(x: int64):>int64> x: int64):>int64 => f(x)

poly_wrap = (v) => {
    let base = v
    let inc = (d: int64) => base + d
    inc(1) + inc(2)
}

nested_closures = (a: int64 b: int64):>int64 => {
    let outer_x = a + 10
    let outer_y = b + 20
    let f1 = (k: int64):>int64 => {
        let mid = outer_x + k
        let f2 = (m: int64):>int64 => mid + outer_y + m
        f2(3) + f2(4)
    }
    apply(@f1 5) + apply(@f1 6)
}

alias_narrow = (opt: int64?):>int64 => {
    if opt not=? none {
        let v = opt
        let g = (d: int64):>int64 => v + d
        return g(7)
    }
    -1
}

fn_0 = (x: int64):>int64 => { let a = x + 1; let b = a + 2; a + b }
fn_1 = (x: int64):>int64 => { let a = x + 3; let b = a + 4; a + b }
fn_2 = (x: int64):>int64 => { let a = x + 5; let b = a + 6; a + b }

main = ():>void => {
    let p1 = poly_wrap(10)
    let p2 = poly_wrap(20)
    let nc = nested_closures(1 2)
    let a1 = alias_narrow(30)
    let a2 = alias_narrow(none)
    let s = fn_0(1) + fn_1(2) + fn_2(3)
    printl("reclaim:{p1}:{p2}:{nc}:{a1}:{a2}:{s}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_sym_reclaim_and_local_cold_dewy(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'reclaim_dewy.dewy'
    src.write_text(SYM_RECLAIM_AND_LOCAL_COLD_DEWY)
    out = _build_and_run(compiler, src, tmp_path / 'reclaim_dewy', release=release)
    # poly_wrap(10)=23, poly_wrap(20)=43, nc: f1(5)=(16+22+3)+(16+22+4)=83, f1(6)=(17+22+3)+(17+22+4)=85 => 168
    # alias_narrow(30)=37, alias_narrow(none)=-1, fn_0(1)=6, fn_1(2)=14, fn_2(3)=22 => s=42
    assert out == 'reclaim:23:43:168:37:-1:42'


LOCAL_COLD_JO_WLOOP_SOA = r'''
struct Point:
    x: int
    y: int

make_loop_captures = () -> int:
    total = 0
    i = 0
    loop i < 4:
        acc = i * 10
        acc = acc + 1
        f = () -> int: acc + 2
        acc = acc + 3
        total = total + f()
        i = i + 1
    total

run_soa = () -> int:
    ps: soa Point[] = [Point(1, 2), Point(3, 4), Point(5, 6)]
    loop mut p in ps:
        p.x = p.x * 2
        p.y = p.y + 10
    s = 0
    loop p in ps:
        s = s + p.x + p.y
    s

main = ():
    print("cold_jo:{make_loop_captures()}:{run_soa()}")
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_local_cold_wloop_and_soa_jo(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'cold_jo.jo'
    src.write_text(LOCAL_COLD_JO_WLOOP_SOA)
    out = _build_and_run(compiler, src, tmp_path / 'cold_jo', release=release)
    # make_loop_captures: acc = i*10+1, then acc += 3 => i*10+4 (shared across capture), f() = i*10+6
    # sum_{i=0..3} (i*10 + 6) = 6 + 16 + 26 + 36 = 84
    # run_soa: (2+12) + (6+14) + (10+16) = 14 + 20 + 26 = 60
    assert out == 'cold_jo:84:60'


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_effect_scan_uint8_stamp_wrap(compiler, tmp_path, release):  # noqa: F811
    # > 260 distinct functions to force uint8 es_fn_stamp / es_seen wrap past 255 -> 0 -> 1.
    lines = ['$runtime_checks']
    lines.append('f_0 = (x: int64):>int64 => x + 1')
    for i in range(1, 280):
        prev = f'f_{i - 1}'
        if i % 17 == 0:
            lines.append(f'f_{i} = (x: int64):>int64 => if x >? 0 {{ {prev}(x) + 1 }} else {{ 0 }}')
        else:
            lines.append(f'f_{i} = (x: int64):>int64 => {prev}(x) + 1')
    lines.append('main = ():>void => {')
    lines.append('    let r = f_279(10)')
    lines.append('    printl("wrap:{r}")')
    lines.append('}')
    src = tmp_path / 'stamp_wrap.dewy'
    src.write_text('\n'.join(lines) + '\n')
    out = _build_and_run(compiler, src, tmp_path / 'stamp_wrap', release=release)
    assert out == 'wrap:290'
