"""Regression tests for Batch 61 optimizations:
- Wave 1A: Dewy int_lit fast path, node_when_known-gated xw_numeric, inline xe_binary
- Wave 1B: single-pass arg scan, nominal struct/array filtering, mono_fn shortcut
- Wave 1C: decl_values / vd_decl fast paths, inline Local zeroing, bk_stmt_loop_plain
- Wave 2A: dewy_reader let/assign/exprstmt/return fast paths & decimal/unscoped/semi guards
- Wave 2B: lazy per-name xs_field_mask, pre-sized facts_slice_prep buffers
- Wave 3A: lex_scan_loop inline blank/indent/dedent/bracket newlines & multi-char ops
- Wave 3B: mem_copy prelude_merge_decls shifts, direct fact_new push, node_clone_tree & xz_walk
- Wave 4A: module_lookup_now/is_private, rtn_flags/mono resolve_type_name, split ct_resolve_type,
  fn_sig_slow/signature_enter, arg_cost_rest guards, cb_check_body_now param loop
- Wave 4B: rd_dc_intersection_next angle/shr/angle_assign tracking, fact_obliged exact_count_nodes
  guard, check_call_expr bit 512 + lazy values_settled, parser_expr ident.ident batching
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


def test_wave1_wave2_checker_and_reader_fast_paths(compiler, tmp_path):
    """Dewy int_lit/xe_binary, nominal/mono call resolution, vd_decl/blocks, dewy_reader, lazy xs_field_mask."""
    src = tmp_path / 'w12.dewy'
    src.write_text(
        '$runtime_checks\n'
        'Base:type = type of error\n'
        'Child:type = type of Base & [code:int64]\n'
        'Pair:type = [a:int64 b:int64]\n'
        'pair_sum = (self:Pair):>int64 => self.a + self.b\n'
        'pair_bump = (@self:Pair d:int64):>void => {\n'
        '    self.a += d\n'
        '    self.b -= 1\n'
        '}\n'
        'pick = (x:int64):>int64 => x * 2 + 1\n'
        'pick = (x:string):>int64 => x.length\n'
        'pick = (xs:array<int64>):>int64 => xs.length * 10\n'
        'pick = (p:Pair):>int64 => p.pair_sum()\n'
        'generic_id = <T>(v:T):>T => {\n'
        '    let tmp = v\n'
        '    return tmp\n'
        '}\n'
        'classify = (e:Base):>int64 => if e is? Child { e.code } else { -1 }\n'
        'main = ():>void => {\n'
        '    let x = 7\n'
        '    let y = 3\n'
        '    let z = x + y * 2 - 1\n'
        '    let ok = (z >? 10) and (x >=? 7) and (y <=? 3) and (x not=? y)\n'
        '    let p = Pair[4 9]\n'
        '    p.pair_bump(6)\n'
        '    let arr:array<int64> = [1 2 3 4]\n'
        '    let a = pick(5)\n'
        '    let b = pick("hello")\n'
        '    let c = pick(arr)\n'
        '    let d = pick(p)\n'
        '    let g = generic_id(z)\n'
        '    let ce:Base = Child[code=42]\n'
        '    let cl = classify(ce)\n'
        '    let s = 0; s = 1; s += 2; s *= 3\n'
        '    print("{z} {ok} {a} {b} {c} {d} {g} {cl} {s}")\n'
        '}\n',
        encoding='utf-8',
    )
    expected = '12 true 11 5 40 18 12 42 9'
    assert _build_and_run(compiler, src, tmp_path / 'w12_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w12_rel', release=True) == expected
    assert _build_and_run(
        compiler, src, tmp_path / 'w12_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected


def test_wave3a_jo_lexer_inline_ops_and_indent_dedent(compiler, tmp_path):
    """Jo lex_scan_loop inline -=, *=, <=, >=, ->, ??, <<, >>, **, blank lines, single/multi dedent, brackets."""
    src = tmp_path / 'w3a_lex.jo'
    src.write_text(
        'struct Box:\n'
        '    v: int\n'
        '\n'
        'get = (self: Box) -> int:\n'
        '    self.v\n'
        '\n'
        'compute = (a: int, b: int, opt: int?) -> int:\n'
        '    x = opt ?? a\n'
        '    x -= 2\n'
        '    x *= 3\n'
        '    total = (\n'
        '        x\n'
        '        + (b << 2)\n'
        '        + (b >> 1)\n'
        '    )\n'
        '    if a <= b:\n'
        '        if b >= 4:\n'
        '            total += 10\n'
        '        total += 1\n'
        '    else:\n'
        '        total -= 1\n'
        '\n'
        '    # multi-level dedent and nested bracketed expressions\n'
        '    ys = [\n'
        '        1,\n'
        '        2,\n'
        '        3,\n'
        '    ]\n'
        '    loop y in ys:\n'
        '        if y > 0:\n'
        '            if y < 3:\n'
        '                total += y\n'
        '    bx = Box(v = total)\n'
        '    bx.get() + bx.v\n'
        '\n'
        'main = ():\n'
        '    r1 = compute(5, 6, none)\n'
        '    r2 = compute(8, 2, 10)\n'
        '    print("{r1} {r2}")\n',
        encoding='utf-8',
    )
    # r1: x=(5-2)*3=9; total=9+24+3=36; a<=b & b>=4 -> +10+1=47; +1+2=50; 50+50=100
    # r2: x=(10-2)*3=24; total=24+8+1=33; else -> 32; +1+2=35; 35+35=70
    expected = '100 70'
    assert _build_and_run(compiler, src, tmp_path / 'w3a_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w3a_rel', release=True) == expected
    assert _build_and_run(
        compiler, src, tmp_path / 'w3a_noavx', extra_env={'DEWY_NO_AVX': '1'}
    ) == expected


def test_wave3b_wave4_facts_cloning_types_and_intersections(compiler, tmp_path):
    """fact_new direct push, node_clone_tree, rd_dc_intersection_next angle/shr/angle_assign,
    resolve_type_name, fn_sig_slow, arg_cost_rest, fact_obliged dynamic shifts, and private module lookup."""
    mod = tmp_path / 'helper_mod.dewy'
    mod.write_text(
        '$runtime_checks\n'
        '_secret_val = ():>int64 => 99\n'
        'public_val = ():>int64 => _secret_val() + 1\n',
        encoding='utf-8',
    )
    src = tmp_path / 'w4_all.dewy'
    src.write_text(
        '$runtime_checks\n'
        'from p"helper_mod.dewy" import (public_val)\n'
        'Grid:type = array<array<int64>>\n'
        'Lookup:type = dict<string array<int64>>\n'
        'Bounded:type = [tag:int64<i => 0 <=? i <? 100>=5]\n'
        'WrapArr:type = array<uint32<overflow=\'wrap\'> length=4>\n'
        'GenericBox:type = <T>[item:T count:int64=1]\n'
        'Named:type = [name:string]\n'
        'Aged:type = [age:int64]\n'
        'Person:type = Named & Aged & [score:int64]\n'
        'sum_checked = (xs:array<int64>):>int64 => {\n'
        '    let acc:int64 = 0\n'
        '    let i:int64 = 0\n'
        '    loop i <? xs.length {\n'
        '        acc += xs[i]\n'
        '        i += 1\n'
        '    }\n'
        '    acc\n'
        '}\n'
        'shift_dyn = (x:int64 n:int64<k => 0 <=? k <? 8>):>int64 => x << n\n'
        'wrap_pair = <T>(a:T b:T):>array<T> => {\n'
        '    let out:array<T> = [a b]\n'
        '    out\n'
        '}\n'
        'main = ():>void => {\n'
        '    let g:Grid = [[1 2] [3 4]]\n'
        '    let m:Lookup = ["k" -> [10 20 30]]\n'
        '    let b = Bounded[]\n'
        '    let w:WrapArr = [1 2 3 4]\n'
        '    let gb = GenericBox[item="ok"]\n'
        '    let p = Person[name="Ada" age=30 score=95]\n'
        '    let s1 = sum_checked(g[0]) + sum_checked(g[1])\n'
        '    let s2 = sum_checked(m.get("k") ?? [])\n'
        '    let sh = shift_dyn(3 4)\n'
        '    let wp = wrap_pair(100 200)\n'
        '    let r:rational = 1.5\n'
        '    let rw:rational<int64> = 2\n'
        '    let rd = r + rw\n'
        '    print("{public_val()} {s1} {s2} {b.tag} {w[3]} {gb.item} {p.name}:{p.age}:{p.score} {sh} {wp[1]} {rd}")\n'
        '}\n',
        encoding='utf-8',
    )
    expected = '100 10 60 5 4 ok Ada:30:95 48 200 3.5'
    assert _build_and_run(compiler, src, tmp_path / 'w4_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w4_rel', release=True) == expected


def test_wave4a_jo_type_spelling_still_rejected_in_dewy(compiler, tmp_path):
    """rtn_flags table in resolve_type_name still rejects Jo type spellings (i64/str/u8) in Dewy files."""
    src = tmp_path / 'bad_jo_type.dewy'
    src.write_text(
        '$runtime_checks\n'
        'f = (x:i64):>i64 => x + 1\n'
        'main = ():>void => { print("{f(1)}") }\n',
        encoding='utf-8',
    )
    res = _build(compiler, src, tmp_path / 'bad_jo_type_exe')
    assert res.returncode != 0
    assert 'int64' in (res.stdout + res.stderr)


def test_wave4b_jo_ident_dot_ident_batch_parse(compiler, tmp_path):
    """parse_binary_slow ident.ident batching handles field chains, binary ops, method calls, and indexing."""
    src = tmp_path / 'w4b_parse.jo'
    src.write_text(
        'struct Inner:\n'
        '    xs: int[]\n'
        '    bias: int\n'
        'struct Outer:\n'
        '    inner: Inner\n'
        '    scale: int\n'
        'calc = (o: Outer, i: int) -> int:\n'
        '    v = o.inner.xs[i] * o.scale + o.inner.bias\n'
        '    if o.scale > 1 and o.inner.bias >= 0:\n'
        '        return v + o.inner.xs.len()\n'
        '    v\n'
        'main = ():\n'
        '    o = Outer(inner = Inner(xs = [4, 7, 9], bias = 3), scale = 2)\n'
        '    print("{calc(o, 1)} {o.inner.xs[0] + o.inner.xs[2]}")\n',
        encoding='utf-8',
    )
    # calc(o, 1): 7*2 + 3 = 17, + len(3) = 20; 4+9 = 13
    expected = '20 13'
    assert _build_and_run(compiler, src, tmp_path / 'w4b_dbg', release=False) == expected
    assert _build_and_run(compiler, src, tmp_path / 'w4b_rel', release=True) == expected


def test_wave1c_decl_values_bare_multi_value_binding(compiler, tmp_path):
    """decl_values fast path preserves bare 0-arg multi-value bindings (`let q = fw`)."""
    src = tmp_path / 'w1c_multi.dewy'
    src.write_text(
        '$runtime_checks\n'
        'add = (a:int64 b:int64):>int64 => a + b\n'
        'fw = ():>(int64 int64) => { 3 4 }\n'
        'main = ():>void => {\n'
        '    let q = fw\n'
        '    print("{add(q)}")\n'
        '}\n',
        encoding='utf-8',
    )
    assert _build_and_run(compiler, src, tmp_path / 'w1c_multi_dbg', release=False) == '7'
    assert _build_and_run(compiler, src, tmp_path / 'w1c_multi_rel', release=True) == '7'
