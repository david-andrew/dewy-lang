"""Tests for Batch 52 optimizations: in-run dewy_env DEWY_* env cache, dn_init_symbols,
emit_findb AVX2/SSE2 single-cursor + vpbroadcastb, scan_index/prelude_ops,
same-type/single-literal numeric joins, chunked lex_scan_loop/dx_lex_loop,
panic_node_walk zero-bool walk, release short-branch expansion & emit_memeq,
Pass-1 high-pressure leaf-loop RA, and ir_line_run/dw_line_chunk spill cuts.
"""
import os
import re
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler_bin, tmp_path, name, source, release=False, extra_env=None):
    src = tmp_path / f'{name}.dewy'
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


def test_batch52_release_short_branches_memeq_and_leaf_loop_ra(compiler, tmp_path):  # noqa: F811
    source = r'''
$runtime_checks

helper_add=(x:int64 y:int64 z:int64):>int64=>{
    if x <? -999999 {return helper_add(0 y z)}
    x * 3 + y * 5 + z
}

# Exercises shrink-wrapped early return (x_sw_active), short else_ (jmp8),
# short brif (jcc8), loop + cold bounds check (M_NULLF + x_cold_if_end),
# and short forward branch over a call with live caller-saved values.
branch_mix=(xs:array<int64> flag:int64):>int64=>{
    if flag <? -999999 {return branch_mix(xs 0)}
    if xs.length =? 0 {return -1}
    if flag =? 0 {return xs[0]}
    let acc:int64=0
    let k:int64=0
    loop k <? xs.length {
        let v=xs[k]
        if (v & 1) =? 0 {
            acc += v + 2
        } else {
            acc += v - 1
        }
        k += 1
    }
    let a=acc + 1
    let b=flag + 2
    if flag >? 1 {
        acc=helper_add(acc a b)
    } else {
        acc += a + b
    }
    acc
}

# Exercises emit_memeq short jumps across every width bucket (0,1,2,4,8,15,16,32,40).
check_strings=():>int64=>{
    let pairs:array<[string string]>=[
        ["" ""]
        ["a" "a"]
        ["a" "b"]
        ["ab" "ab"]
        ["ab" "ac"]
        ["abcd" "abcd"]
        ["abcd" "abce"]
        ["abcdefgh" "abcdefgh"]
        ["abcdefgh" "abcdefgX"]
        ["0123456789abcde" "0123456789abcde"]
        ["0123456789abcde" "0123456789abcdX"]
        ["0123456789abcdef" "0123456789abcdef"]
        ["0123456789abcdef" "0123456789abcdeX"]
        ["0123456789abcdef0123456789abcdef" "0123456789abcdef0123456789abcdef"]
        ["0123456789abcdef0123456789abcdef" "0123456789abcdef0123456789abcdeX"]
        ["0123456789abcdef0123456789abcdef01234567" "0123456789abcdef0123456789abcdef01234567"]
        ["0123456789abcdef0123456789abcdef01234567" "0123456789abcdef0123456789abcdef0123456X"]
    ]
    let mask:int64=0
    loop i in [0..pairs.length) {
        let eq_v=pairs[i][0] =? pairs[i][1]
        let bit:int64=if eq_v {1} else {0}
        mask=(mask << 1) | bit
        if pairs[i][0] =? pairs[i][1] {mask += 1000}
    }
    mask
}

# High-pressure zero-call leaf loop (>10 live loop-spanning ints) exercising Pass-1 leaf-loop RA.
leaf_heavy=(a:array<int64> n:int64 s0:int64 s1:int64 s2:int64 s3:int64):>int64=>{
    if n <? -999999 {return leaf_heavy(a 0 s0 s1 s2 s3)}
    let v0:int64<overflow='wrap'>=int64<overflow='wrap'>(s0)
    let v1:int64<overflow='wrap'>=int64<overflow='wrap'>(s1)
    let v2:int64<overflow='wrap'>=int64<overflow='wrap'>(s2)
    let v3:int64<overflow='wrap'>=int64<overflow='wrap'>(s3)
    let v4:int64<overflow='wrap'>=v0 + v1
    let v5:int64<overflow='wrap'>=v2 + v3
    let v6:int64<overflow='wrap'>=v0 xor v2
    let v7:int64<overflow='wrap'>=v1 xor v3
    let i:int64=0
    loop i <? n {
        let x=int64<overflow='wrap'>(a[i])
        v0 += x + v4
        v1 += (x << 1) xor v5
        v2 += v0 - v6
        v3 += v1 + v7
        v4=v4 xor v2
        v5 += v3
        v6 += v4
        v7=v7 xor v5
        i += 1
    }
    int64((v0 + v1 + v2 + v3 + v4 + v5 + v6 + v7) & int64<overflow='wrap'>(0x7fffffff))
}

main=():>void=>{
    let xs:array<int64>=[3 4 5 6 7 8 9 10]
    let empty:array<int64>=[]
    printl("bm_empty={branch_mix(empty 1)}")
    printl("bm0={branch_mix(xs 0)}")
    printl("bm1={branch_mix(xs 1)}")
    printl("bm2={branch_mix(xs 2)}")
    printl("str={check_strings()}")
    printl("leaf={leaf_heavy(xs xs.length 11 23 37 53)}")
}
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'b52_rel', source, release=False)
    rel_exe, rel_out = _build_and_run(compiler, tmp_path, 'b52_rel', source, release=True)
    assert rel_out == dbg_out

    dis = subprocess.run(['objdump', '-d', str(rel_exe)], capture_output=True, text=True, timeout=patience(30))
    if dis.returncode == 0:
        m_bm = re.search(r'<branch_mix>:\n(.*?)(?:\n\n|\Z)', dis.stdout, re.S)
        assert m_bm is not None
        short_bm = re.findall(r':\t(?:7[0-9a-f]|eb) [0-9a-f]{2}\s+', m_bm.group(1))
        assert len(short_bm) >= 4, f'expected short rel8 branches in branch_mix:\n{m_bm.group(1)}'


def test_batch52_env_cache_no_avx_and_multiline_debug(compiler, tmp_path):  # noqa: F811
    # Multi-blank-line gaps exercise ir_line_run & dw_line_chunk; strings/comments/raw strings
    # exercise scan_index, emit_findb (both AVX2 and DEWY_NO_AVX=1 SSE2), and dx_lex_loop.
    source = r'''
$runtime_checks

# Comment line with "quotes" and 'single' and \ escapes


greet=(name:string):>string=>{
    let raw=r"raw\path\with\slashes"


    let tag="hello"
    "{tag}:{name}:{raw}"
}


main=():>void=>{
    let a=greet("alpha")


    let b=greet("beta")
    printl("{a}|{b}")
}
'''
    _, avx_out = _build_and_run(
        compiler, tmp_path, 'b52_avx', source, release=False,
        extra_env={'DEWY_EMIT_WORKERS': '1'},
    )
    _, sse_out = _build_and_run(
        compiler, tmp_path, 'b52_sse', source, release=False,
        extra_env={'DEWY_EMIT_WORKERS': 'invalid_val', 'DEWY_NO_AVX': '1'},
    )
    _, w2_out = _build_and_run(
        compiler, tmp_path, 'b52_w2', source, release=True,
        extra_env={'DEWY_EMIT_WORKERS': '2', 'DEWY_NO_AVX': '1'},
    )
    assert avx_out == sse_out == w2_out
    assert r'hello:alpha:raw\path\with\slashes|hello:beta:raw\path\with\slashes' in avx_out


def test_batch52_numeric_joins_chunked_lexer_and_panic_walk(compiler, tmp_path):  # noqa: F811
    # Generate >1500 tokens so chunked lex_scan_loop/dx_lex_loop and panic_node_walk
    # exercise multi-chunk/deep-tree paths, plus single-literal numeric joins (int64, uint64, int32, uint8).
    lines = [
        '$runtime_checks',
        '',
        'num_joins=(a:int64 b:uint64 c:int32 d:uint8):>int64=>{',
        '    let r0=if a >? 10 {a + 1} else {42}',
        '    let r1=if b >? uint64(5) {b + 3} else {uint64(7)}',
        '    let r2=if c <? 0 {0} else {c + 2}',
        '    let r3=if d <? uint8(200) {d + 1} else {uint8(255)}',
        '    let hx=0x1f + 0b1010 + 0',
        '    r0 + int64(r1) + int64(r2) + int64(r3) + hx',
        '}',
        '',
        'big_sum=(x:int64):>int64=>{',
        '    let s:int64=x',
    ]
    for i in range(260):
        lines.append(f'    if (s + {i}) >? -100 {{s += ({i % 7}) + (if (x & 1) =? 0 {{1}} else {{2}})}}')
    lines += [
        '    s',
        '}',
        '',
        'main=():>void=>{',
        '    printl("nj={num_joins(12 uint64(9) int32(4) uint8(10))}")',
        '    printl("bs0={big_sum(0)}")',
        '    printl("bs1={big_sum(1)}")',
        '}',
    ]
    source = '\n'.join(lines) + '\n'
    _, dbg_out = _build_and_run(compiler, tmp_path, 'b52_num_lex', source, release=False)
    _, rel_out = _build_and_run(compiler, tmp_path, 'b52_num_lex', source, release=True)
    assert dbg_out == rel_out
    assert 'nj=83\n' in dbg_out
