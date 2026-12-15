"""Tests for Batch 53 optimizations: post-inline .bss zero-init elision & slot redirection,
static hot-cold call-graph emit_queue placement, paged sparse exact/isolation caches and
collect_in linear/promoted dedup, 4-syscall Linux read_source & in-run source handoff,
AVX2 vpshufb dx_lazy_end, single-AVX2-session sc_next_line0/lx_body_end, +8 padded lexers,
and exact memset/memcpy clobber union for zero-frame leaf/tail functions.
"""
import os
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler_bin, tmp_path, name, source, release=False, extra_env=None, ext='.dewy'):
    src = tmp_path / f'{name}{ext}'
    exe = tmp_path / f'{name}_{"rel" if release else "dbg"}'
    src.write_text(source)
    cmd = [compiler_bin, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60), env=env)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30), env=env)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return exe, ran.stdout


def test_batch53_bss_zero_init_elision_and_order_emit_queue(compiler, tmp_path):  # noqa: F811
    source = r'''
$runtime_checks

Pair:type=[a:int64 b:int64 c:int64 d:int64]
let g_zero_struct:Pair=Pair(0 0 0 0)
let g_part_struct:Pair=Pair(0 42 0 99)
let g_zero_arr:array<int64 length=4>=[0 0 0 0]
let g_mix_arr:array<int64 length=4>=[0 7 0 11]
let g_dict:dict<int64 int64>=[]
let g_mutated:int64=0

bump_mutated=():>int64=>{
    g_mutated = g_mutated + 5
    g_mutated
}

# Mutate g_mutated before g_after is initialized; g_after must still be initialized cleanly.
let g_side:int64=bump_mutated
let g_after:int64=0

reset_mutated=():>int64=>{
    g_mutated = 0
    g_mutated
}

let g_reset:int64=reset_mutated

# Exercise hot/cold bands, faddr callbacks, and memset/memcpy leaf-tail zero-frame codegen.
cb_add=(x:int64 y:int64):>int64=>{
    if x <? -999999 {return cb_add(0 y)}
    x + y * 2
}

leaf_zero_tail=(p:ptr<uint8> n:int64 flag:int64):>int64=>$unsafe {
    if flag <? -999999 {return leaf_zero_tail(p n 0)}
    if flag =? 0 {return cb_add(n 3)}
    mem_set(p uint8(0) n)
    n + flag
}

leaf_copy_tail=(dst:ptr<uint8> src:ptr<uint8> n:int64 extra:int64):>int64=>$unsafe {
    if extra <? -999999 {return leaf_copy_tail(dst src n 0)}
    if extra =? 0 {return cb_add(n 5)}
    mem_copy(dst src n)
    n + extra
}

main=():>void=>$unsafe {
    g_dict[3]=123
    let fn_ptr:<(int64 int64):>int64>=@cb_add
    let buf:array<uint8>=fill(uint8(77) 32)
    let src:array<uint8>=fill(uint8(9) 32)
    let r1=leaf_zero_tail(buf.ptr 16 1)
    let r2=leaf_zero_tail(buf.ptr 10 0)
    let r3=leaf_copy_tail(buf.ptr + 16 src.ptr 16 2)
    let r4=leaf_copy_tail(buf.ptr src.ptr 10 0)
    printl("zs={g_zero_struct.a},{g_zero_struct.b},{g_zero_struct.c},{g_zero_struct.d}")
    printl("ps={g_part_struct.a},{g_part_struct.b},{g_part_struct.c},{g_part_struct.d}")
    printl("za={g_zero_arr[0]},{g_zero_arr[3]} ma={g_mix_arr[1]},{g_mix_arr[3]}")
    printl("d={g_dict[3]} side={g_side} after={g_after} mut={g_mutated} rst={g_reset}")
    printl("cb={fn_ptr(4 5)} r={r1},{r2},{r3},{r4} b0={buf[0]} b15={buf[15]} b16={buf[16]} b31={buf[31]}")
}
'''
    _, out_dbg = _build_and_run(compiler, tmp_path, 'bss_order', source, release=False)
    _, out_rel = _build_and_run(compiler, tmp_path, 'bss_order', source, release=True)
    expected = (
        'zs=0,0,0,0\n'
        'ps=0,42,0,99\n'
        'za=0,0 ma=7,11\n'
        'd=123 side=5 after=0 mut=0 rst=0\n'
        'cb=14 r=17,16,18,20 b0=0 b15=0 b16=9 b31=9\n'
    )
    assert out_dbg == expected
    assert out_rel == expected


def test_batch53_avx2_dx_lazy_end_and_padded_lexer_edge_cases(compiler, tmp_path):  # noqa: F811
    # Library file with lazy-skipped bodies exercising all mod-32 alignments for 18/19-digit
    # numbers without '0', 1+18 underscore literals, based literals, imports, block comments,
    # quotes, raw strings, and short identifiers near EOF (< 8 bytes).
    lib_lines = ['$runtime_checks\n']
    for pad in range(32):
        sp = ' ' * pad
        # 18-digit number without '0' -> still fits in int64, can be skipped cleanly
        lib_lines.append(f'ok18_{pad}=():>int64=>{{{sp}let v=123456789123456789; v}}\n')
        # 19-digit number without '0' -> wide literal, must NOT be mis-skipped
        lib_lines.append(f'wide19_{pad}=():>int=>{{{sp}let v=1234567891234567891; v}}\n')
    lib_lines.append('under19=():>int=>{let v=1__________________; v}\n')
    lib_lines.append('based_hex=():>int64=>{let v=0x2a; v}\n')
    lib_lines.append('has_cmt=():>int64=>{# line comment\n#{ nested #{ block }# }#\nlet x="hello"; let r=r\'a\\b\'; 42}\n')
    lib_lines.append('use_me=(a:int64 b:int64):>int64=>a + b\n')
    (tmp_path / 'lazy_edge_lib.dewy').write_text(''.join(lib_lines))

    # Also test a tiny short-tail file whose final identifier is within the last 8 bytes.
    (tmp_path / 'tiny_mod.dewy').write_text('ab=(xy:int64):>int64=>xy')

    main_src = r'''
$runtime_checks
from p"lazy_edge_lib.dewy" import (use_me wide19_0 wide19_7 wide19_15 wide19_24 wide19_31 ok18_13 based_hex has_cmt)
from p"tiny_mod.dewy" import ab

main=():>void=>{
    let s=use_me(10 20) + ab(4) + based_hex + has_cmt
    let w0=wide19_0
    let w7=wide19_7
    let w15=wide19_15
    let w24=wide19_24
    let w31=wide19_31
    let ok=ok18_13
    printl("{s} {ok} {w0 =? w7} {w7 =? w15} {w15 =? w24} {w24 =? w31}")
}
'''
    _, out_avx = _build_and_run(compiler, tmp_path, 'lazy_main', main_src, release=False)
    _, out_noavx = _build_and_run(
        compiler, tmp_path, 'lazy_main_noavx', main_src, release=False, extra_env={'DEWY_NO_AVX': '1'}
    )
    expected = '118 123456789123456789 true true true true\n'
    assert out_avx == expected
    assert out_noavx == expected


def test_batch53_collect_in_overload_dedup_and_read_source_errors(compiler, tmp_path):  # noqa: F811
    # >24 overloads triggers promotion from linear (<=24) to cl_mark dedup in collect_in.
    structs = [f'S{k}:type=[v:int64]' for k in range(28)]
    fns = [f'pick=(x:S{k}):>int64=>x.v + {k}' for k in range(28)]
    source = '\n'.join([
        '$runtime_checks',
        *structs,
        *fns,
        'main=():>void=>{',
        '    let a=pick(S0(10))',
        '    let b=pick(S12(20))',
        '    let c=pick(S27(30))',
        '    printl("{a},{b},{c}")',
        '}',
    ]) + '\n'
    _, out = _build_and_run(compiler, tmp_path, 'overload28', source, release=False)
    assert out == '10,32,57\n'

    # read_source error handling: missing file and directory path (EISDIR) fail cleanly.
    missing = subprocess.run(
        [compiler, 'build', str(tmp_path / 'does_not_exist.dewy'), '-o', str(tmp_path / 'x1')],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert missing.returncode != 0
    adir = tmp_path / 'adir'
    adir.mkdir()
    isdir = subprocess.run(
        [compiler, 'build', str(adir), '-o', str(tmp_path / 'x2')],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert isdir.returncode != 0
    # Empty source file compiles cleanly or reports a clean diagnostic (never crashes).
    empty = tmp_path / 'empty.dewy'
    empty.write_text('')
    emp = subprocess.run(
        [compiler, 'check', str(empty)],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert emp.returncode in (0, 1)


def test_batch53_jo_scan_comments_and_lx_body_end_parity(compiler, tmp_path):  # noqa: F811
    # Exercise sc_next_line0 and lx_body_end consecutive top-level '#' comments,
    # indented '#' comments, short strings, raw strings, and char literals in .jo.
    jo_lib = tmp_path / 'jo_scan_lib.jo'
    jo_lib.write_text(
        '# leading comment 1\n'
        '# leading comment 2\n'
        '# leading comment 3\n'
        '\n'
        'skipped_fn = (n: int) -> int:\n'
        '    # indented comment 1\n'
        '    s = "simple string"\n'
        '    c = \'a\'\n'
        '    e = \'\\n\'\n'
        '    r = r"raw \\ string"\n'
        '    t = ""\n'
        '    # indented comment 2\n'
        '    n + 1\n'
        '# top-level comment between decls 1\n'
        '# top-level comment between decls 2\n'
        'used_fn = (a: int, b: int) -> int:\n'
        '    # body comment\n'
        '    a * 10 + b\n'
        '# trailing comment at EOF'
    )
    jo_main = (
        'from "jo_scan_lib.jo" import used_fn\n'
        'main = ():\n'
        '    print(used_fn(4, 2))\n'
    )
    _, out_avx = _build_and_run(compiler, tmp_path, 'jo_main', jo_main, release=False, ext='.jo')
    _, out_noavx = _build_and_run(
        compiler, tmp_path, 'jo_main_noavx', jo_main, release=False, extra_env={'DEWY_NO_AVX': '1'}, ext='.jo'
    )
    assert out_avx == '42\n'
    assert out_noavx == '42\n'
