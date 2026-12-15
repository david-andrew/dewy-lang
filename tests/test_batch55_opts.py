"""Regression tests for Batch 55 optimizations:
- const fixed-array and dynamic-array globals promoted to .rodata (scalars, int, negative/wrap values)
- compact baseline x64 RC & COW-uniqueness stubs (single-threaded, multi-threaded concurrent/spawn,
  custom drop functions, arbitrary-precision int)
- sound type-based global-alias checks for @mutparam borrowing (positive & negative aliasing through
  same-type globals, nested structs, arrays, fixed arrays, optionals, unions, and sibling args)
- facts_compare/facts_arith/facts_capture/facts_loops read-only FactState queries and relational scratch
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


RODATA_FIXED_ARRAY_PROG = r'''
$runtime_checks

const U8_LUT: array<uint8 length=8> = [uint8(0) uint8(1) uint8(17) uint8(127) uint8(128) uint8(200) uint8(254) uint8(255)]
const I32_LUT: array<int32 length=6> = [int32(-2147483647) int32(-1) int32(0) int32(42) int32(1024) int32(2147483647)]
const I64_LUT: array<int64 length=4> = [-9000000000000 -1 0 9000000000000]
const BOOL_LUT: array<bool length=4> = [false true true false]
const F64_LUT: array<float64 length=4> = [-1.5 0.0 2.25 100.5]
const WRAP_U8: array<uint8 length=4> = [uint8<overflow='wrap'>(256) uint8<overflow='wrap'>(257) uint8<overflow='wrap'>(-1) uint8<overflow='wrap'>(511)]
const MATH_LUT: array<int length=4> = [-100 0 42 1000000]
const DYN_I64: array<int64> = [10 -20 30 -40 50]

sum_u8 = (xs: array<uint8 length=8>):>int64 => {
    let s: int64 = 0
    loop i in [0..8) { s += int64(xs[i]) }
    s
}

main = ():>void => {
    let errs: int64 = 0
    if sum_u8(U8_LUT) not=? 982 { errs += 1 }
    if I32_LUT[0] not=? int32(-2147483647) or I32_LUT[5] not=? int32(2147483647) { errs += 1 }
    if I64_LUT[0] + I64_LUT[3] not=? 0 or I64_LUT[1] not=? -1 { errs += 1 }
    if BOOL_LUT[0] or not BOOL_LUT[1] or not BOOL_LUT[2] or BOOL_LUT[3] { errs += 1 }
    if F64_LUT[0] + F64_LUT[2] not=? 0.75 or F64_LUT[3] not=? 100.5 { errs += 1 }
    if WRAP_U8[0] not=? uint8(0) or WRAP_U8[1] not=? uint8(1) or WRAP_U8[2] not=? uint8(255) or WRAP_U8[3] not=? uint8(255) { errs += 1 }
    if MATH_LUT[0] + MATH_LUT[2] not=? -58 or MATH_LUT[3] not=? 1000000 { errs += 1 }
    if DYN_I64.length not=? 5 or DYN_I64[0] + DYN_I64[1] + DYN_I64[4] not=? 40 { errs += 1 }
    # Copying a const fixed array into a mutable local must not affect the const global.
    let copy_u8 = U8_LUT
    copy_u8[2] = uint8(99)
    if copy_u8[2] not=? uint8(99) or U8_LUT[2] not=? uint8(17) { errs += 1 }
    # Dynamic const array COW copy must also leave the rodata global untouched.
    let copy_dyn = DYN_I64
    copy_dyn[0] = 999
    if copy_dyn[0] not=? 999 or DYN_I64[0] not=? 10 { errs += 1 }
    printl("rodata:{errs}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_const_fixed_array_rodata_promotion(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'rodata_arr.dewy'
    exe = tmp_path / 'rodata_arr'
    src.write_text(RODATA_FIXED_ARRAY_PROG)
    cmd = [compiler, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == 'rodata:0'


BASELINE_RC_COW_STUBS_PROG = r'''
$runtime_checks

Bag: type = [
    tag: int64 = 0
    vals: array<int64> = []
    name: string = ""
]

make_nested = (n: int64):>array<array<int64>> => {
    let out: array<array<int64>> = []
    loop i in [0..n) {
        out.push([i i + 1 i + 2])
    }
    out
}

cow_mutate = (xs: array<int64> idx: int64 val: int64):>array<int64> => {
    let copy = xs
    copy[idx] = val
    copy
}

worker_one = (shared: array<int64> shared_bag: Bag):>int64 => {
    let local = shared
    local[0] = 100
    let lb = shared_bag
    lb.vals.push(40)
    local[0] + local[7] + lb.vals.length + lb.tag
}

worker_two = (shared: array<int64> shared_bag: Bag):>int64 => {
    let local = shared
    local[7] = 800
    let lb = shared_bag
    lb.vals[0] = 99
    local[0] + local[7] + lb.vals[0]
}

main = ():>void => {
    let errs: int64 = 0
    # 1. Single-threaded COW array uniqueness (arr_uniq + rc_inc + rc_dec_plain)
    let a: array<int64> = [10 20 30 40]
    let b = cow_mutate(a 1 999)
    if a[1] not=? 20 or b[1] not=? 999 { errs += 1 }
    let c = b
    c.push(50)
    if b.length not=? 4 or c.length not=? 5 or c[4] not=? 50 { errs += 1 }

    # 2. Nested arrays and structs with custom drop functions (rc_dec_fn)
    let nested = make_nested(6)
    let nested2 = nested
    nested2[2][1] = 777
    if nested[2][1] not=? 3 or nested2[2][1] not=? 777 { errs += 1 }

    let bags: array<Bag> = [Bag(tag=1 vals=[1 2 3] name="one") Bag(tag=2 vals=[4 5] name="two")]
    let bags2 = bags
    bags2[0].vals.push(99)
    if bags[0].vals.length not=? 3 or bags2[0].vals.length not=? 4 { errs += 1 }

    # 3. Arbitrary-precision int (math_int) allocations and drops
    let big: int = 1
    loop i in [1..40) { big = big * i }
    let big2 = big
    big2 = big2 + 1
    if big2 - big not=? 1 { errs += 1 }

    # 4. Multi-threaded concurrent spawn (sets mt_flag != 0, exercises atomic paths in rc/cow stubs)
    let shared: array<int64> = [1 2 3 4 5 6 7 8]
    let shared_bag = Bag(tag=42 vals=[10 20 30] name="shared")
    concurrent {
        let t1 = spawn worker_one(shared shared_bag)
        let t2 = spawn worker_two(shared shared_bag)
    }
    if t1 not=? 154 or t2 not=? 900 { errs += 1 }
    if shared[0] not=? 1 or shared[7] not=? 8 or shared_bag.vals.length not=? 3 or shared_bag.vals[0] not=? 10 { errs += 1 }
    printl("stubs:{errs}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_baseline_x64_rc_and_cow_stubs(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'rc_cow_stubs.dewy'
    exe = tmp_path / 'rc_cow_stubs'
    src.write_text(BASELINE_RC_COW_STUBS_PROG)
    cmd = [compiler, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == 'stubs:0'


MUTPARAM_GLOBAL_ALIAS_PROG = r'''
$runtime_checks

Big: type = [
    a: int64 = 0
    b: int64 = 0
    c: int64 = 0
    d: int64 = 0
    xs: array<int64> = []
]

Other: type = [
    u: int64 = 0
    v: int64 = 0
]

Mid: type = [
    k: int64 = 0
    inner: Big = Big()
]

Outer: type = [
    tag: int64 = 0
    mid: Mid = Mid()
]

let g_unrelated: int64 = 0
let g_unrelated_arr: array<int64> = [1 2 3]
let g_other: Other = Other(u=1 v=2)

let g_big: Big = Big(a=10 b=11 c=12 d=13 xs=[10])
let g_outer: Outer = Outer(tag=1 mid=Mid(k=2 inner=Big(a=20 b=21 c=22 d=23 xs=[20])))
let g_fixed: array<Big length=2> = [Big(a=35 b=36 c=37 d=38 xs=[35]) Big(a=36 b=37 c=38 d=39 xs=[36])]
let g_opt: Big | none = Big(a=40 b=41 c=42 d=43 xs=[40])
let g_union: Big | Other = Big(a=50 b=51 c=52 d=53 xs=[50])
let g_rec: [a: int64 b: int64 c: int64 d: int64] = [a=60 b=61 c=62 d=63]

# Positive case: callee writes only unrelated globals, so borrowing @s as read-only is sound.
read_touching_unrelated = (s: Big):>int64 => {
    g_unrelated += 1
    g_unrelated_arr[0] = g_unrelated
    g_other.u = g_unrelated
    s.a + s.b + s.xs[0]
}

call_unrelated = (@s: Big):>int64 => read_touching_unrelated(s)

# Negative soundness cases: callee writes a global that CAN alias/contain @s.
# s is passed by value, so s MUST observe its pre-mutation snapshot even after the global is mutated!
read_and_clobber_direct = (s: Big):>int64 => {
    let before = s.a
    g_big.a = 999
    g_big.xs[0] = 999
    let after = s.a
    let arr_after = s.xs[0]
    before * 10000 + after * 100 + arr_after
}
via_direct = (@s: Big):>int64 => read_and_clobber_direct(s)

read_and_clobber_nested = (s: Big):>int64 => {
    let before = s.a
    g_outer.mid.inner.a = 888
    let after = s.a
    before * 1000 + after
}
via_nested = (@s: Big):>int64 => read_and_clobber_nested(s)

read_and_clobber_fixed = (s: Big):>int64 => {
    let before = s.a
    g_fixed[0].a = 755
    let after = s.a
    before * 1000 + after
}
via_fixed = (@s: Big):>int64 => read_and_clobber_fixed(s)

read_and_clobber_opt = (s: Big | none):>int64 => {
    let before = if s not=? none { s.a } else { -1 }
    g_opt = Big(a=666 b=0 c=0 d=0 xs=[0])
    let after = if s not=? none { s.a } else { -1 }
    before * 1000 + after
}
via_opt = (@s: Big | none):>int64 => read_and_clobber_opt(s)

read_and_clobber_union = (s: Big | Other):>int64 => {
    let before = match s {
        <Big> => s.a
        _ => -1
    }
    g_union = Big(a=555 b=0 c=0 d=0 xs=[0])
    let after = match s {
        <Big> => s.a
        _ => -1
    }
    before * 1000 + after
}
via_union = (@s: Big | Other):>int64 => read_and_clobber_union(s)

read_and_clobber_rec = (s: [a: int64 b: int64 c: int64 d: int64]):>int64 => {
    let before = s.a
    g_rec.a = 444
    let after = s.a
    before * 1000 + after
}
via_rec = (@s: [a: int64 b: int64 c: int64 d: int64]):>int64 => read_and_clobber_rec(s)

# Sibling argument side-effect test (mwr_walk): mutating g_big in arg 2 must NOT corrupt arg 1!
clobber_direct_ret = ():>int64 => {
    g_big.a = 333
    1
}
pair_reader = (s: Big k: int64):>int64 => s.a * 10 + k
via_sibling = (@s: Big):>int64 => pair_reader(s clobber_direct_ret())

main = ():>void => {
    let errs: int64 = 0
    let local_big = Big(a=5 b=6 c=7 d=8 xs=[9])
    if call_unrelated(@local_big) not=? 20 or g_unrelated not=? 1 or g_other.u not=? 1 { errs += 1 }
    if via_direct(@g_big) not=? 101010 { errs += 1 }
    if via_nested(@g_outer.mid.inner) not=? 20020 { errs += 1 }
    if via_fixed(@g_fixed[0]) not=? 35035 { errs += 1 }
    if via_opt(@g_opt) not=? 40040 { errs += 1 }
    if via_union(@g_union) not=? 50050 { errs += 1 }
    if via_rec(@g_rec) not=? 60060 { errs += 1 }
    g_big.a = 77
    if via_sibling(@g_big) not=? 771 { errs += 1 }
    printl("alias:{errs}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_mutparam_global_alias_soundness(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'mutparam_alias.dewy'
    exe = tmp_path / 'mutparam_alias'
    src.write_text(MUTPARAM_GLOBAL_ALIAS_PROG)
    cmd = [compiler, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == 'alias:0'


FACTS_AND_POOLS_PROG = r'''
# Exercises fact_compare, fact_distance, fact_relational, fc_if statement short-circuit,
# fact_loop_header, fact_index_apart/fact_tags_apart, positive_bound, and effect_scan
# WITHOUT $runtime_checks so every index access must be statically proven safe.
Slot: type = [
    val: int64 | none = none
    weight: int64 = 0
]

check_relational_chain = (xs: array<int64<overflow='wrap'>> a: int64 b: int64 c: int64):>int64<overflow='wrap'> => {
    if a <? 0 or a >=? b or b >=? c or c >=? xs.length { return -1 }
    # Proves a < c < xs.length via relational chain without runtime checks
    let total: int64<overflow='wrap'> = 0
    # Statement-only if (fc_if short-circuit: no value mark)
    if xs[a] >? 0 {
        total += xs[a]
    } else {
        total -= xs[a]
    }
    total += xs[b] + xs[c]
    total
}

check_loop_invariants = (xs: array<int64<overflow='wrap'>>):>int64<overflow='wrap'> => {
    let n = xs.length
    if n <=? 1 { return 0 }
    let i: int64 = 0
    let j: int64 = n - 1
    let acc: int64<overflow='wrap'> = 0
    loop i <? j {
        acc += xs[i] + xs[j]
        i += 1
        j -= 1
    }
    acc
}

check_apart_optional_tags = (slots: array<Slot> i: int64 j: int64):>int64 => {
    if i <? 0 or i >=? slots.length or j <? 0 or j >=? slots.length { return 0 }
    if slots[i].val =? none and slots[j].val not=? none {
        # Disjoint presence tags prove i != j
        if i =? j { return -999 }
        return 1
    }
    0
}

main = ():>void => {
    let xs: array<int64<overflow='wrap'>> = [3 5 7 11 13 17]
    let r1 = check_relational_chain(xs 0 2 5)
    let r2 = check_loop_invariants(xs)
    let slots: array<Slot> = [Slot(val=none weight=1) Slot(val=42 weight=2)]
    let r3 = check_apart_optional_tags(slots 0 1)
    printl("facts:{r1}:{r2}:{r3}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_facts_relational_loop_and_tags_apart(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'facts_batch55.dewy'
    exe = tmp_path / 'facts_batch55'
    src.write_text(FACTS_AND_POOLS_PROG)
    cmd = [compiler, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == 'facts:27:56:1'


def test_pools_canonical_node_exts_and_effect_scan(compiler, tmp_path):  # noqa: F811
    # Generate a multi-function Dewy module with >4500 AST nodes, binary ops, and string
    # literals to exercise dn_tok_pool growth, canonical NodeExt sharing, and es_seen:uint16.
    lines = ['$runtime_checks', '']
    for i in range(120):
        lines.append(
            f'f_{i} = (x: int64):>int64 => {{ '
            f'let a = x + {i}; let b = a * 2 - {i}; '
            f'let c = if b >? {i} {{ b + 1 }} else {{ b - 1 }}; '
            f'c + (a & 7) }}'
        )
    lines.append('main = ():>void => {')
    lines.append('    let s: int64 = 0')
    for i in range(120):
        lines.append(f'    s += f_{i}({i})')
    lines.append('    printl("pool:{s}")')
    lines.append('}')
    src = tmp_path / 'pools_large.dewy'
    exe = tmp_path / 'pools_large'
    src.write_text('\n'.join(lines) + '\n')
    built = subprocess.run([compiler, 'build', str(src), '-o', str(exe)], capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    # Verify exact expected sum: for each i, a = 2i, b = 3i, c = 3i+1 (i>0) else -1, plus (2i & 7).
    expected = sum((3 * i + (1 if 3 * i > i else -1)) + ((2 * i) & 7) for i in range(120))
    assert ran.stdout.strip() == f'pool:{expected}'

