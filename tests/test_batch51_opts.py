"""Tests for Batch 51 optimizations: bool branch fold, short rel8 branches,
iterative exact_prep_rec / direct-write node_clone_tree, baseline single-pass exact,
demand-driven zonk / nested FK_NORMAL isolation, resolve_fn_call mutating methods,
and dx_lazy_end rarer-sentinel scanning.
"""
import re
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler_bin, tmp_path, name, source, release=False):
    src = tmp_path / f'{name}.dewy'
    exe = tmp_path / f'{name}_{"rel" if release else "dbg"}'
    src.write_text(source)
    cmd = [compiler_bin, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return exe, ran.stdout


def test_bool_branch_fold_and_short_rel8_branches(compiler, tmp_path):  # noqa: F811
    source = r'''
$runtime_checks

classify=(a:int64 b:int64 c:int64 d:int64):>int64=>{
    if a <? -999999 {return classify(0 b c d)}
    let score:int64=0
    if a >? 0 and b >? 0 and c not=? d {
        score += 10
    }
    if not (a <=? 0 or b <=? 0) and (c <? d or d =? 7) {
        score += 20
    }
    let cond=(a =? 1 or b =? 2) and not (c =? 3 and d =? 4)
    if cond {
        score += 40
    } else {
        score += 5
    }
    if a =? 0 or (b >? 10 and c >? 10 and d >? 10) {
        score += 100
    }
    score
}

short_and_long_branches=(n:int64 mode:int64):>int64=>{
    if n <? -999999 {return short_and_long_branches(0 mode)}
    let acc:int64=0
    loop i in [0..n) {
        if (i & 1) =? 0 {
            acc += i + 1
        } else {
            acc += i * 2
        }
    }
    # Force a long (>127 byte) forward branch alongside short ones.
    if mode =? 1 {
        let w=int64<overflow='wrap'>(acc)
        let s0=w + 1
        let s1=s0 * 3 + int64<overflow='wrap'>(n)
        let s2=s1 xor (s0 << 2)
        let s3=s2 + s1 * 5 - s0
        let s4=s3 xor (s2 >> 1)
        let s5=s4 + s3 * 7 + int64<overflow='wrap'>(mode)
        let s6=s5 xor (s4 << 3)
        let s7=s6 + s5 * 11 - s2
        let s8=s7 xor (s6 >> 2)
        let s9=s8 + s7 * 13 + s1
        let s10=s9 xor (s8 << 1)
        let s11=s10 + s9 * 17 - s3
        let s12=s11 xor (s10 >> 3)
        let s13=s12 + s11 * 19 + s4
        let s14=s13 xor (s12 << 2)
        let s15=s14 + s13 * 23 - s5
        acc=int64((s15 + s14 + s13 + s12) & int64<overflow='wrap'>(0x7fffffff))
    } else if mode =? 2 {
        acc += 99
    } else {
        acc -= 7
    }
    acc
}

main=():>void=>{
    let sum:int64<overflow='wrap'>=0
    loop a in [-1..3) {
        loop b in [0..3) {
            loop c in [2..5) {
                loop d in [3..8) {
                    sum=sum * int64<overflow='wrap'>(31) + int64<overflow='wrap'>(classify(a b c d))
                }
            }
        }
    }
    printl("cls={sum}")
    printl("sl0={short_and_long_branches(12 0)}")
    printl("sl1={short_and_long_branches(12 1)}")
    printl("sl2={short_and_long_branches(12 2)}")
    printl("sl3={short_and_long_branches(0 1)}")
}
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'b51_fold_rel8', source, release=False)
    rel_exe, rel_out = _build_and_run(compiler, tmp_path, 'b51_fold_rel8', source, release=True)
    assert rel_out == dbg_out

    dis = subprocess.run(['objdump', '-d', str(rel_exe)], capture_output=True, text=True, timeout=patience(30))
    if dis.returncode == 0:
        m_cls = re.search(r'<classify>:\n(.*?)(?:\n\n|\Z)', dis.stdout, re.S)
        assert m_cls is not None
        body_cls = m_cls.group(1)
        # Short 2-byte conditional/unconditional branches (7x / eb) should be emitted in release.
        short_br = re.findall(r':\t(?:7[0-9a-f]|eb) [0-9a-f]{2}\s+', body_cls)
        assert len(short_br) >= 3, f'expected short rel8 branches in classify:\n{body_cls}'
        # Bool branch fold should eliminate setcc materialization across all folded if-chains
        # (at most 1 setcc from the nested `not (c =? 3 and d =? 4)` value expression).
        setcc_ops = re.findall(r'\tset[a-z]+\s+', body_cls)
        assert len(setcc_ops) <= 1, f'expected bool branch fold to eliminate setcc in classify:\n{body_cls}'

        m_sl = re.search(r'<short_and_long_branches>:\n(.*?)(?:\n\n|\Z)', dis.stdout, re.S)
        assert m_sl is not None
        short_sl = re.findall(r':\t(?:7[0-9a-f]|eb) [0-9a-f]{2}\s+', m_sl.group(1))
        assert len(short_sl) >= 2, f'expected short rel8 branches in short_and_long_branches:\n{m_sl.group(1)}'


def test_exact_prep_clone_zonk_resolve_and_lazy_scan(compiler, tmp_path):  # noqa: F811
    source = r'''
$runtime_checks

Pair:type=<T>[first:T second:T]

Box:type=[vals:array<int64>=[]]

bump=(@b:Box delta:int64):>int64=>{
    loop i in [0..b.vals.length) {
        b.vals[i] += delta
    }
    b.vals.length
}

# Deeply nested exact arithmetic expression (tests iterative exact_prep_rec and single-pass baseline exact).
deep_exact=(x:int64 y:int64):>int64=>{
    let a=((((x + 1) + (y + 2)) + ((x + 3) + (y + 4))) + (((x + 5) + (y + 6)) + ((x + 7) + (y + 8))))
    let b=((((a - x) + (y * 2)) - ((x * 3) - y)) + (((a + 9) - 4) + ((y + 11) - 3)))
    a + b
}

# Generic tree with match/if/loop/tuples (tests direct-write node_clone_tree).
fold_pair=<T>(p:Pair<T> count:int64 f:((T T):>T)):>T=>{
    let acc=p.first
    loop i in [0..count) {
        if (i & 1) =? 0 {
            acc=f(acc p.second)
        } else {
            acc=f(p.first acc)
        }
    }
    acc
}

# Self-contained nested FK_NORMAL helper vs inferred return helper (tests checker_bodies tvar isolation & zonk).
leaf_exact=(n:int64):>int64=>{
    let total:int64=0
    loop i in [0..n) {
        total += i * 2 + 1
    }
    total
}

infer_sum=(n:int64)=>{
    if n <=? 0 {return 0}
    n + infer_sum(n - 1)
}

caller_mixed=(n:int64):>int64=>{
    let a=leaf_exact(n)
    let b=infer_sum(n)
    let xs:array<int64>=[5 1 4 2 3]
    xs.sort()
    xs.reverse()
    xs.push(a + b)
    let bx=Box([10 20 30])
    let nbx=bx.bump(xs[0])
    xs[xs.length - 1] + bx.vals[1] + nbx
}

# Exercise dx_lazy_end edge cases: >18-digit literals with and without '0' across mod-8 alignments,
# based literals, '=>' inside body, and identifiers containing 'from'/'import'/'m'.
lazy_align_0=():>uint64=>{11111111111111111111}
lazy_align_1=():>uint64=>{ 11111111111111111112}
lazy_align_2=():>uint64=>{  11111111111111111113}
lazy_align_3=():>uint64=>{   11111111111111111114}
lazy_align_4=():>uint64=>{    11111111111111111115}
lazy_align_5=():>uint64=>{     11111111111111111116}
lazy_align_6=():>uint64=>{      11111111111111111117}
lazy_align_7=():>uint64=>{       11111111111111111118}

lazy_edge_no_zero=():>uint64=>{
    let transform:uint64=1111111111111111111
    let important:uint64=9999999999999999999
    let pad:uint64=1234567891234567891
    transform + (important - pad) + (lazy_align_1() - lazy_align_0()) + (lazy_align_3() - lazy_align_2()) + (lazy_align_5() - lazy_align_4()) + (lazy_align_7() - lazy_align_6())
}

lazy_edge_zero_and_base=():>uint64=>{
    let a:uint64=0x123456789abcdef
    let b:uint64=10000000000000000000
    let f=(v:uint64):>uint64=>v + 7
    f(a) + (b - 9999999999999999990)
}

# Unused body skipped lazily containing strings with braces-like text, comments, and 'm' words.
lazy_unused_skipped=(k:int64):>int64=>{
    # comment with } and => and import and from
    let from_val=k + 1
    let import_val=from_val * 2
    let s="not a brace; just text with m and > and 0"
    if s.length >? 0 {import_val} else {from_val}
}

main=():>void=>{
    printl("ex={deep_exact(3 5)}")
    let p=Pair<int64>(2 7)
    printl("fp={fold_pair(p 5 (a:int64 b:int64):>int64=>a + b)}")
    printl("cm={caller_mixed(6)}")
    printl("lz1={lazy_edge_no_zero()}")
    printl("lz2={lazy_edge_zero_and_base()}")
}
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'b51_front_mid', source, release=False)
    _, rel_out = _build_and_run(compiler, tmp_path, 'b51_front_mid', source, release=True)
    assert rel_out == dbg_out
    assert 'ex=' in dbg_out
    assert 'fp=27' in dbg_out
    assert 'lz1=9876543219876543223' in dbg_out
    assert 'lz2=81985529216486912' in dbg_out
