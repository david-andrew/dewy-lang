"""Regression tests for Batch 65 optimizations:
- Wave 1A/1B: cold-path splits in fact_cond_out, check_place, scope_join_begin,
  bl_try_emit_map_probe_find, binary_rest, exact_count_bound, fact_assume,
  fact_arithmetic, and struct_ctor
- Wave 2A: lexer slot32/dk-hoist/256-entry dx_sym2_tbl, unsafe SIMD module_paths,
  and split fact_slice_prepare_fast
- Wave 2B: x_emit_load fusion past non-emitting IR ops in --release
- Wave 2C/2D: bulk reserve+__set_len+mem_set resize loops, pooled parse_span_into,
  256-entry uint8-indexed lookup tables, and split parse_type_primary / parse_string_token_slow
- Wave 3: bulk named_decls append, tb_packed_seen guard in resolve_fn_call(_slow),
  and cold-path outlines in resolve_fn_call_slow, coerce_slow, and bl_emit_cond_fail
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


def test_wave1_facts_places_binary_struct_and_maps(compiler, tmp_path):
    """Exercises split fact_cond_out, check_place, scope_join_begin, binary_rest
    (str/bool/ptr/enum equality), exact_count_bound, fact_assume, fact_arithmetic,
    struct_ctor, and map probe/find."""
    src = tmp_path / 'b65_w1.dewy'
    src.write_text(
        '$runtime_checks\n'
        'Color:type = \'red\' | \'green\' | \'blue\'\n'
        'Pair:type = [a:int64=10 b:int64=20 tag:Color=\'red\']\n'
        'let g_acc:int64 = 0\n'
        'bump_global = (d:int64):>void => { g_acc += d }\n'
        'bounded_sum = (xs:array<int64> lo:int64 hi:int64):>int64 => {\n'
        '    let s:int64 = 0\n'
        '    if lo >=? 0 and hi <=? xs.length and lo <=? hi {\n'
        '        let i:int64 = lo\n'
        '        loop i <? hi {\n'
        '            s += xs[i]\n'
        '            i += 1\n'
        '        }\n'
        '    }\n'
        '    s\n'
        '}\n'
        'enum_and_str_eq = (c1:Color c2:Color s1:string s2:string b1:bool b2:bool):>int64 => {\n'
        '    let r:int64 = 0\n'
        '    if c1 =? c2 { r += 1 }\n'
        '    if c1 not=? \'blue\' { r += 2 }\n'
        '    if s1 =? s2 { r += 4 }\n'
        '    if b1 =? b2 { r += 8 }\n'
        '    if (b1 | b2) and not (b1 & false) { r += 16 }\n'
        '    r\n'
        '}\n'
        'main = ():>void => {\n'
        '    let p0 = Pair[]\n'
        '    let p1 = Pair[b=7 tag=\'green\']\n'
        '    bump_global(p0.a + p0.b + p1.a + p1.b)\n'
        '    let xs:array<int64> = [1 2 3 4 5 6]\n'
        '    let bs = bounded_sum(xs 1 5)\n'
        '    let eqv = enum_and_str_eq(p0.tag p1.tag "hi" "hi" true false)\n'
        '    let m:dict<string int64> = []\n'
        '    m["alpha"] = 10\n'
        '    m["beta"] = 20\n'
        '    m["gamma"] = 30\n'
        '    m["delta"] = 40\n'
        '    let mv = (m.get("beta") ?? 0) + (m.get("delta") ?? 0) + (m.get("missing") ?? 5)\n'
        '    print("{g_acc} {bs} {eqv} {mv}")\n'
        '}\n',
        encoding='utf-8',
    )
    # g_acc = 10+20+10+7 = 47; bs = 2+3+4+5 = 14; eqv = 0+2+4+0+16 = 22; mv = 20+40+5 = 65
    expected = '47 14 22 65'
    assert _build_and_run(compiler, src, tmp_path / 'b65_w1_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'b65_w1_rel', release=True) == expected


def test_wave2b_x_emit_load_fusion_and_cond_fail(compiler, tmp_path):
    """Exercises x_emit_load fusion past non-emitting IR (iconst/nop/dead materializations)
    for cmp, if/brif, and (load & mask) ==/!= 0 across widths, plus bl_emit_cond_fail
    mask/pow2/ptr[i].field fast paths."""
    src = tmp_path / 'b65_w2b.dewy'
    src.write_text(
        '$runtime_checks\n'
        'Rec:type = [u8v:uint8 i16v:int16 u32v:uint32 i64v:int64 fl:int64]\n'
        'eval_rec = (r:ptr<Rec> idx:int64):>int64 => $unsafe {\n'
        '    let out:int64 = 0\n'
        '    let p = r + idx\n'
        '    let f = p[0].fl\n'
        '    let c = 123456\n'
        '    if (f & 0x55) =? 0 { out += 1 }\n'
        '    if (f & 0xAA) not=? 0 { out += 2 }\n'
        '    if (f % 8) =? 0 { out += 4 }\n'
        '    if p[0].u8v =? uint8(7) { out += 8 }\n'
        '    if p[0].i16v <? int16(0) { out += 16 }\n'
        '    if p[0].u32v >? uint32(100) { out += 32 }\n'
        '    if p[0].i64v =? 999 { out += 64 }\n'
        '    if r[idx].i64v =? 999 { out += 128 }\n'
        '    if (p[0].u8v & uint8(1)) not=? uint8(0) { out += 256 }\n'
        '    if c >? 0 and p[0].i64v not=? 0 { out += 512 }\n'
        '    out\n'
        '}\n'
        'main = ():>void => $unsafe {\n'
        '    let arr:array<Rec> = [\n'
        '        Rec[u8v=uint8(7) i16v=int16(-3) u32v=uint32(250) i64v=999 fl=0xA8]\n'
        '        Rec[u8v=uint8(4) i16v=int16(5) u32v=uint32(10) i64v=0 fl=0x55]\n'
        '    ]\n'
        '    let a = eval_rec(arr.ptr 0)\n'
        '    let b = eval_rec(arr.ptr 1)\n'
        '    print("{a} {b}")\n'
        '}\n',
        encoding='utf-8',
    )
    # arr[0]: fl=0xA8 (0b10101000): &0x55==0 (+1), &0xAA!=0 (+2), %8==0 (+4), u8v==7 (+8),
    #   i16v<0 (+16), u32v>100 (+32), i64v==999 (+64), r[idx].i64v==999 (+128), u8v&1!=0 (+256), +512 => 1023
    # arr[1]: fl=0x55 (0b01010101): &0x55!=0, &0xAA==0, %8!=0, u8v=4, i16v=5, u32v=10, i64v=0 => 0
    expected = '1023 0'
    assert _build_and_run(compiler, src, tmp_path / 'b65_w2b_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'b65_w2b_rel', release=True) == expected


def test_wave2d_3_types_strings_overloads_coerce_and_packed(compiler, tmp_path):
    """Exercises split parse_type_primary, parse_string_token_slow (escapes, raw,
    doubled braces, single brace, interpolation with format and =), bulk zero_defer /
    fn_addr growth, overloaded calls (named_decls removal), coerce_slow, and packed arrays."""
    sub = tmp_path / 'sub'
    sub.mkdir()
    mod = sub / 'helper.dewy'
    mod.write_text(
        '$runtime_checks\n'
        'add_it = (a:int64 b:int64):>int64 => a + b\n'
        'add_it = (a:float64 b:float64):>float64 => a + b\n'
        'add_it = (a:string b:string):>string => "{a}:{b}"\n',
        encoding='utf-8',
    )
    src = tmp_path / 'b65_w2d3.dewy'
    src.write_text(
        '$runtime_checks\n'
        'from p"./sub//./helper.dewy" import (add_it)\n'
        'apply2 = (f:<(int64 int64):>int64> a:int64 b:int64):>int64 => f(a b)\n'
        'many_defers = (n:int64):>int64 => {\n'
        '    let acc:int64 = n\n'
        '    let a1:array<int64> = [1]\n'
        '    let a2:array<int64> = [2]\n'
        '    let a3:array<int64> = [3]\n'
        '    let a4:array<int64> = [4]\n'
        '    let a5:array<int64> = [5]\n'
        '    let a6:array<int64> = [6]\n'
        '    let a7:array<int64> = [7]\n'
        '    let a8:array<int64> = [8]\n'
        '    acc + a1[0] + a2[0] + a3[0] + a4[0] + a5[0] + a6[0] + a7[0] + a8[0]\n'
        '}\n'
        'count_bits = (bits:array<bool>):>int64 => {\n'
        '    let c:int64 = 0\n'
        '    loop b in bits { if b { c += 1 } }\n'
        '    c\n'
        '}\n'
        'main = ():>void => {\n'
        '    let pair:[int64 string] = [apply2((x:int64 y:int64):>int64 => x * y  6 7) add_it("ok" "yes")]\n'
        '    let flt:float64 = add_it(1.5 2.5)\n'
        '    let i_to_f:float64 = int64(3)\n'
        '    let s_esc = "a\\nb\\t\\{\\}"\n'
        '    let s_raw = r"raw\\{x}"\n'
        '    let s_one = "\\{"\n'
        '    let x:int64 = 7\n'
        '    let s_int = "v={x} f={fmt\'.1f\'(flt)}"\n'
        '    let md = many_defers(4)\n'
        '    let pk:array<bool packed=uint8> = [true false true true false true]\n'
        '    let pc = count_bits(pk)\n'
        '    let opt_n:int64? = none\n'
        '    let opt_v:int64? = 12\n'
        '    print("{pair[0]} {pair[1]} {int64(flt + i_to_f)} {(s_esc as array<uint8>).length} {(s_raw as array<uint8>).length} {s_one} [{s_int}] {md} {pc} {opt_n ?? 0} {opt_v ?? 0}")\n'
        '}\n',
        encoding='utf-8',
    )
    # pair[0]=42, pair[1]=ok:yes, flt+i_to_f=7, s_esc="a\nb\t{}" len 6, s_raw="raw\{x}" len 7,
    # s_one="{", s_int="v=7 f=4.0", md=4+36=40, pc=4, opt_n=0, opt_v=12
    expected = '42 ok:yes 7 6 7 { [v=7 f=4.0] 40 4 0 12'
    assert _build_and_run(compiler, src, tmp_path / 'b65_w2d3_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'b65_w2d3_rel', release=True) == expected


def test_wave2d_jo_parser_types_and_strings(compiler, tmp_path):
    """Directly exercises split parse_type_primary and parse_string_token_slow in the .jo parser."""
    src = tmp_path / 'b65_jo.jo'
    src.write_text(
        'apply = (f: (int, int) -> int, a: int, b: int) -> int: f(a, b)\n'
        'main = ():\n'
        '    m: {str: int} = {"k": 9}\n'
        '    p: (int, str) = (apply((x, y): x + y, 3, 4), "ok")\n'
        '    s_esc = "a\\nb\\t{{}}"\n'
        '    s_raw = r"raw\\{x}"\n'
        '    s_one = "{"\n'
        '    x = 7\n'
        '    f = 4.0\n'
        '    s_int = "v={x} {x=} {f:.1f}"\n'
        '    print("{p.0} {p.1} {m[\"k\"]} {len(s_esc)} {len(s_raw)} {s_one} [{s_int}]")\n',
        encoding='utf-8',
    )
    expected = '7 ok 9 6 7 { [v=7 x=7 4.0]'
    assert _build_and_run(compiler, src, tmp_path / 'b65_jo_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'b65_jo_rel', release=True) == expected


def test_wave1b_binary_rest_union_and_string_set_checks(compiler, tmp_path):
    """Guards binary_rest's enum fast path against tagged unions and unordered string sets."""
    src_ok = tmp_path / 'b65_union_eq.dewy'
    src_ok.write_text(
        '$runtime_checks\n'
        'Val:type = int64 | string\n'
        'Op:type = \'push\' | \'pop\' | \'add\'\n'
        'main = ():>void => {\n'
        '    let a:Val = "hi"\n'
        '    let b:Val = "hi"\n'
        '    let c:Val = 7\n'
        '    let d:Val = 7\n'
        '    let m:dict<Val int64> = []\n'
        '    m[a] = 10\n'
        '    m[c] = 32\n'
        '    let op1:Op = \'push\'\n'
        '    let op2:Op = \'push\'\n'
        '    let sum = (if a =? b { 1 } else { 0 }) + (if a =? c { 2 } else { 0 }) + (if c =? d { 4 } else { 0 }) + (if op1 =? op2 { 8 } else { 0 }) + m[b] + m[d]\n'
        '    print("{sum}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, src_ok, tmp_path / 'b65_union_eq_dbg', release=False) == '55'
    assert _build_and_run(compiler, src_ok, tmp_path / 'b65_union_eq_rel', release=True) == '55'

    src_bad_union = tmp_path / 'b65_union_ord.dewy'
    src_bad_union.write_text(
        'Val:type = int64 | string\n'
        'cmp = (a:Val b:Val):>bool => a <? b\n'
        'main = ():>void => { print("{cmp(1 2)}") }\n',
        encoding='utf-8',
    )
    res_union = _build(compiler, src_bad_union, tmp_path / 'b65_union_ord_bin')
    assert res_union.returncode != 0
    assert 'operator <? is not defined' in (res_union.stdout + res_union.stderr)

    src_bad_strset = tmp_path / 'b65_strset_ord.dewy'
    src_bad_strset.write_text(
        'Op:type = \'push\' | \'pop\' | \'add\'\n'
        'cmp = (a:Op b:Op):>bool => a <? b\n'
        'main = ():>void => { print("{cmp(\'push\' \'pop\')}") }\n',
        encoding='utf-8',
    )
    res_strset = _build(compiler, src_bad_strset, tmp_path / 'b65_strset_ord_bin')
    assert res_strset.returncode != 0
    assert 'has no order' in (res_strset.stdout + res_strset.stderr)
