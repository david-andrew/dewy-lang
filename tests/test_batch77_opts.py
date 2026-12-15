"""Focused regression tests for Batch 77 optimizations:
- opt_rewrite / opt_cleanup: post-CSE single-use load narrowing (and/shru/shrs/
  zext/sext), multi-def width_mask propagation, block/if-value mov retargeting,
  and iterated opt_bool_branch_fold.
- x64_encode / x64_emit / x64_allocate: movzbl/movzwl without REX.W, compact
  testb/testl memory mask tests, single-use 64-bit load+ALU folding,
  generalized spill forwarding across ld/cmp/indexed loads/stores/call saves,
  and+cmp+select -> test+cmov fusion, inverted cmov, call-result memory address
  forwarding (store_addr_in_rax/load_addr_in_rax), and call_pref overrides.
- backend_analysis: brtable arm weighting via enclosing target block.
- dwarf_format: register-resident dw_line_chunk DWARF line encoding.
- frontend / facts / AST / checker: lexer 1-char ident & digit loops,
  ast_mk/node_mk zero-refill path, fact_type/fact_domain/fact_scalar/fact_new/
  fact_constant fast paths, and FnInst.call_api_flags + cce_resolve_many.
"""
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout


def test_load_narrowing_multidef_width_mask_and_bool_fold(compiler, tmp_path):  # noqa: F811
    code = '''
Word:type=int64<overflow='wrap'>
UWord:type=uint64<overflow='wrap'>

Packed:type=[
    a:uint64=0
    b:int64=0
    c:uint64=0
]

# Post-CSE single-use load narrowing on and/shru/shrs/zext/sext, plus negative
# cases where adjacent high bytes are non-zero or multiple uses exist.
narrow_loads = (xs:array<Packed> idx:Word):>Word => $unsafe {
    let p = xs.ptr + idx
    let lo8 = Word(p[0].a & uint64(0xff))
    let lo16 = Word(p[0].a & uint64(0xffff))
    let lo32 = Word(p[0].a & uint64(0xffffffff))
    let hi8 = Word((p[0].c >> uint64(56)) & uint64(0xff))
    let s32 = Word(int32<overflow='wrap'>(p[0].b))
    let u16 = Word(uint16<overflow='wrap'>(p[0].b))
    let s8 = Word(int8<overflow='wrap'>(p[0].b))
    let odd_mask = Word(p[0].a & uint64(0x1ff))
    # Multi-use load must keep full 64-bit value intact
    let full = p[0].a
    let top_bit = Word((full >> uint64(63)) & uint64(1))
    let mid_byte = Word((full >> uint64(24)) & uint64(0xff))
    lo8 + lo16 + lo32 + hi8 + s32 + u16 + s8 + odd_mask + top_bit * 1000 + mid_byte
}

# Multi-def width_mask across if/else merges, loops, and widened paths.
width_merge = (x:Word flag:bool n:Word):>Word => {
    let v:Word = if flag { x & 0xff } else { (x >> 3) & 0xff }
    let i:Word = 0
    loop i <? n {
        if (i & 1) =? 0 {
            v = (v + i) & 0xff
        } else {
            v = (v xor (i * 7)) & 0xff
        }
        i += 1
    }
    # Widened path: one branch produces high bits -> must NOT drop mask!
    let w:Word = if flag { x & 0xff } else { x * 1000003 + 0x123456789 }
    let kept = w & 0xffff
    (v & 0xff) + kept + (w >> 16)
}

# Iterated opt_bool_branch_fold and block/if-value mov retargeting.
bool_chain = (a:Word b:Word c:Word):>Word => {
    let p = if a >? 0 {
        if b >? 0 { c >? 0 } else { c <? -5 }
    } else {
        b =? 0 and c not=? 0
    }
    let q = if p { a + b >? c } else { a - b <? c }
    let r = if q {
        let t = a * 2 + b
        if t >? 10 { t + 1 } else { t - 1 }
    } else {
        let t = c * 3 - a
        if t <? 0 { -t } else { t + 5 }
    }
    r + (if p { 100 } else { 0 }) + (if not q { 10 } else { 0 })
}

main = ():>void => {
    let xs = [
        Packed(a=uint64<overflow='wrap'>(0x8123456789abcdef) b=-305419896 c=uint64<overflow='wrap'>(0xfe00000000000077))
        Packed(a=uint64<overflow='wrap'>(0x00ff00807f010203) b=0x123456789abc c=uint64<overflow='wrap'>(0x8000000000000001))
    ]
    let r0 = narrow_loads(xs 0)
    let r1 = narrow_loads(xs 1)
    let w0 = width_merge(0x12345 true 6)
    let w1 = width_merge(0x12345 false 6)
    let b0 = bool_chain(4 5 2)
    let b1 = bool_chain(4 -1 -9)
    let b2 = bool_chain(-2 0 7)
    let b3 = bool_chain(-2 1 7)
    print("{r0} {r1} {w0} {w1} {b0} {b1} {b2} {b3}")
}
'''
    # Exact arithmetic check: verify debug == release and deterministic output.
    src = tmp_path / 'narrow_width.dewy'
    src.write_text(code)
    def_bin = tmp_path / 'narrow_width_def'
    rel_bin = tmp_path / 'narrow_width_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    parts = r_def.stdout.strip().split()
    assert len(parts) == 8 and all(p.lstrip('-').isdigit() for p in parts), r_def.stdout


def test_x64_load_alu_spill_forward_cmov_and_call_addr(compiler, tmp_path):  # noqa: F811
    code = '''
Word:type=int64<overflow='wrap'>

Pair:type=[
    x:Word=0
    y:Word=0
    flags:Word=0
]

bump = (a:Word b:Word):>Word => {
    (a * 13 + b * 7) xor (a >> 3)
}

slot_ptr = (@xs:array<Pair> i:Word):>ptr<Pair> => $unsafe {
    xs.ptr + i
}

i32_ptr = (@xs:array<int32> i:Word):>ptr<int32> => $unsafe {
    xs.ptr + i
}

# Call-result pointer immediately dereferenced as signed int32 with non-fused
# multi-use consumer (exercises x64_emit main-loop load_addr_in_rax guard).
call_i32_load_nonfused = (@xs:array<int32> i:Word):>Word => $unsafe {
    let v:Word = Word(i32_ptr(@xs i)[0])
    if v =? 115 { return 1000 }
    if v =? 4 { return 2000 }
    v * 3 + 7
}

# Exercises load+ALU folding, memory testb/testl mask narrowing (and non-narrow
# high-bit tests), sel_is_test (and+cmp0+select -> test+cmov), inverted cmov,
# call-result address forwarding (store_addr_in_rax / load_addr_in_rax), and
# high-pressure spill forwarding across calls, indexed loads/stores, and floats.
x64_kernel = (@xs:array<Pair> @vals:array<Word> @fvals:array<float64> n:Word):>Word => $unsafe {
    $runtime_checks
    let s0 = vals.ptr[0] + 1
    let s1 = vals.ptr[1] + 2
    let s2 = vals.ptr[2] + 3
    let s3 = vals.ptr[3] + 4
    let s4 = vals.ptr[4] + 5
    let s5 = vals.ptr[5] + 6
    let s6 = vals.ptr[6] + 7
    let s7 = vals.ptr[7] + 8
    let s8 = s0 + s1
    let s9 = s2 + s3
    let s10 = s4 + s5
    let s11 = s6 + s7
    let acc:Word = 0
    let i:Word = 0
    loop i <? n {
        let p = xs.ptr + (i & 3)
        # Single-use 64-bit load + ALU folding
        let t1 = s0 + p[0].x
        let t2 = s1 - p[0].y
        let t3 = s2 xor p[0].flags
        let t4 = s3 & p[0].x
        let t5 = s4 | p[0].y
        # Memory testb/testl (low byte, low dword) + high-bit test (>31 bits)
        let m1:Word = if (p[0].flags & 0x20) not=? 0 { t1 } else { t2 }
        let m2:Word = if (p[0].flags & 0x80000000) =? 0 { s5 } else { t3 }
        let m3:Word = if (p[0].flags & (Word(1) << 40)) not=? 0 { t4 } else { t5 }
        # Inverted cmov candidate (r == rb)
        let sel = if (i & 1) =? 0 { m1 } else { m2 }
        let sel2 = if (m3 & 0x10) not=? 0 { sel } else { s6 }
        # Spill forwarding across indexed loads/stores, float stores, and calls
        let idx = i & 7
        let iv = vals.ptr[idx]
        fvals.ptr[idx] = float64(iv) + 0.5
        vals.ptr[idx] = iv + 1
        let c1 = bump(sel2 s7)
        let c2 = bump(c1 s8)
        # Call-result address forwarding: immediate store and immediate load
        let dst = slot_ptr(@xs i & 3)
        dst[0].x = c2 + s9
        let got = slot_ptr(@xs (i + 1) & 3)[0].y
        let pushed_base = xs.length
        if i <? 2 {
            xs.push(Pair(x=c1 y=c2 flags=s10 + s11))
        }
        acc = acc + m1 + m2 + m3 + sel + sel2 + c1 + c2 + got + pushed_base
        i += 1
    }
    let fsum:Word = Word(int64(fvals.ptr[0] + fvals.ptr[1] + fvals.ptr[2] + fvals.ptr[3]))
    acc + s0 + s1 + s2 + s3 + s4 + s5 + s6 + s7 + s8 + s9 + s10 + s11 + fsum
}

main = ():>void => {
    let xs = [
        Pair(x=101 y=202 flags=0x20)
        Pair(x=-55 y=77 flags=0x80000000)
        Pair(x=999 y=-123 flags=Word(1) << 40)
        Pair(x=0x12345 y=0x6789 flags=0x20 | 0x80000000 | (Word(1) << 40))
    ]
    let vals:array<Word> = [3 5 7 11 13 17 19 23]
    let fvals:array<float64> = [0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0]
    let i32s:array<int32> = [int32(115) int32(-19) int32(4)]
    let r = x64_kernel(@xs @vals @fvals 8)
    let c0 = call_i32_load_nonfused(@i32s 0)
    let c1 = call_i32_load_nonfused(@i32s 1)
    let c2 = call_i32_load_nonfused(@i32s 2)
    if xs.length >=? 2 and vals.length >=? 1 {
        print("{r} {xs.length} {xs[0].x} {xs[1].x} {vals[0]} {c0} {c1} {c2}")
    }
}
'''
    src = tmp_path / 'x64_batch77.dewy'
    src.write_text(code)
    def_bin = tmp_path / 'x64_batch77_def'
    rel_bin = tmp_path / 'x64_batch77_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    parts = r_def.stdout.strip().split()
    assert len(parts) == 8 and parts[1] == '6' and parts[5:] == ['1000', '-50', '2000'], r_def.stdout


def test_brtable_loop_dwarf_lines_lexer_facts_and_overloads(compiler, tmp_path):  # noqa: F811
    # Generate enough padded blank lines between functions to exercise medium
    # and large line deltas in dw_line_chunk as well as short deltas.
    gap = '\n' * 90
    code = f'''
Word:type=int64<overflow='wrap'>
UWord:type=uint64<overflow='wrap'>

# Overloaded functions exercising cce_resolve_many (0-arg, 1-arg, 2-arg)
pick = ():>Word => 7
pick = (a:Word):>Word => a * 3 + 1
pick = (a:Word b:Word):>Word => a * 5 + b * 2

# Dense brtable inside a loop (exercises backend_analysis brtable weighting)
dispatch_loop = (n:Word):>Word => {{
    let acc:Word = 0
    let i:Word = 0
    loop i <? n {{
        let k = i & 7
        let v:Word = match k {{
            <0> => acc + 1
            <1> => acc * 2 - i
            <2> => acc + i * 3
            <3> => (acc xor i) + 5
            <4> => acc + pick()
            <5> => acc + pick(i)
            <6> => acc + pick(i k)
            _ => acc - 3
        }}
        acc = v
        i += 1
    }}
    acc
}}
{gap}
# Facts fast paths: primitive fact_type/fact_domain/fact_scalar, wrapping u64,
# comparisons, and >16 local bindings + array indexing proofs.
facts_stress = (xs:array<int64> a:int8 b:uint8 c:int16 d:uint16 e:int32 f:uint32 g:uint64 h:UWord flag:bool):>int => {{
    let v0 = int64(a) + int64(b)
    let v1 = int64(c) + int64(d)
    let v2 = int64(e) + int64(f)
    let v3 = if flag {{ 1 }} else {{ 0 }}
    let v4 = v0 + 1
    let v5 = v1 + 2
    let v6 = v2 + 3
    let v7 = v3 + 4
    let v8 = v4 + v5
    let v9 = v6 + v7
    let v10 = v8 + v9
    let v11 = v10 + 1
    let v12 = v11 + 2
    let v13 = v12 + 3
    let v14 = v13 + 4
    let v15 = v14 + 5
    let v16 = v15 + 6
    let v17 = v16 + 7
    let total = 0
    let i = 0
    loop i <? xs.length {{
        if i <? xs.length and xs[i] >=? 0 {{
            total += xs[i]
        }}
        i += 1
    }}
    let extra = if g >? uint64(0) and h >? UWord(0) {{ 11 }} else {{ 0 }}
    total + v17 + extra
}}

# Lexer edge cases: 1-char idents, underscore/dunder, raw string, digits/hex/underscores.
lexer_check = ():>int64 => {{
    $runtime_checks
    let a = 1
    let _ = 2
    let r = 3
    let __x = 4
    let raw = r"a\\b"
    let n0 = 0
    let n1 = 1_000
    let n2 = 0x10
    let f1 = 1.5
    let f2 = 1e2
    a + r + __x + (raw as array<uint8>).length + n0 + n1 + n2 + int64(f1 + f2)
}}

main = ():>void => {{
    let d = dispatch_loop(24)
    let xs = [10 -3 20 5 0 7]
    let fc = facts_stress(xs int8(-4) uint8(9) int16(-10) uint16(20) int32(30) uint32(40) uint64(5) UWord(6) true)
    let lx = lexer_check
    print("{{d}} {{fc}} {{lx}}")
}}
'''
    _build_and_compare(
        compiler, tmp_path, 'batch77_front_dwarf', code,
        f'{_expected_dispatch(24)} {_expected_facts()} {1 + 3 + 4 + 3 + 0 + 1000 + 16 + 101}',
    )


def _expected_dispatch(n):
    acc = 0
    for i in range(n):
        k = i & 7
        if k == 0:
            v = acc + 1
        elif k == 1:
            v = acc * 2 - i
        elif k == 2:
            v = acc + i * 3
        elif k == 3:
            v = (acc ^ i) + 5
        elif k == 4:
            v = acc + 7
        elif k == 5:
            v = acc + (i * 3 + 1)
        elif k == 6:
            v = acc + (i * 5 + k * 2)
        else:
            v = acc - 3
        acc = v
    return acc


def _expected_facts():
    v0 = -4 + 9
    v1 = -10 + 20
    v2 = 30 + 40
    v3 = 1
    v4 = v0 + 1
    v5 = v1 + 2
    v6 = v2 + 3
    v7 = v3 + 4
    v8 = v4 + v5
    v9 = v6 + v7
    v10 = v8 + v9
    v17 = v10 + 1 + 2 + 3 + 4 + 5 + 6 + 7
    total = 10 + 20 + 5 + 0 + 7
    return total + v17 + 11
