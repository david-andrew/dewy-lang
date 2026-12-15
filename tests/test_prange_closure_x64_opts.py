"""Regression tests for Batch 77 lowering and x64 codegen optimizations."""

import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler, tmp_path, name, source, release=False):
    src = tmp_path / f'{name}.dewy'
    exe = tmp_path / (f'{name}_rel' if release else f'{name}_dbg')
    src.write_text(source)
    cmd = [str(compiler), 'build']
    if release:
        cmd.append('--release')
    cmd.extend([str(src), '-o', str(exe)])
    b = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert b.returncode == 0, f'{name} (release={release}) build failed:\n{b.stdout}\n{b.stderr}'
    r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert r.returncode == 0, f'{name} (release={release}) run failed:\n{r.stdout}\n{r.stderr}'
    return r.stdout, exe


def _assert_default_and_release(compiler, tmp_path, name, source, expected):
    out_dbg, _ = _build_and_run(compiler, tmp_path, name, source, release=False)
    out_rel, exe_rel = _build_and_run(compiler, tmp_path, name, source, release=True)
    assert out_dbg == expected, f'{name} default mismatch:\n{out_dbg!r} != {expected!r}'
    assert out_rel == expected, f'{name} release mismatch:\n{out_rel!r} != {expected!r}'
    return exe_rel


def test_prange_const_switch_and_ranges(compiler, tmp_path):
    source = """\
$runtime_checks
const OP_HALT:uint8 = 0
const OP_ADD:uint8 = 1
const OP_SUB:uint8 = 2
const OP_MUL:uint8 = 3
const OP_XOR:uint8 = 4
const OP_NEG:uint8 = 5
const OP_NOP:uint8 = 6

step_u8 = (op:uint8 acc:int64):>int64 => {
    match op {
        <OP_HALT> => acc
        <OP_ADD> => acc + 7
        <OP_SUB> => acc - 3
        <OP_MUL> => acc * 2
        <OP_XOR> => acc xor 5
        <OP_NEG> => -acc
        <OP_NOP> => acc + 1
        _ => acc + 100
    }
}

classify_i64 = (x:int64):>int64 => {
    match x {
        <-2> => 10
        <-1> => 20
        <0> => 30
        <1..3> => 40
        <4> => 50
        _ => 99
    }
}

sparse_ranges = (x:int64):>int64 => {
    match x {
        <0..10> => 1
        <100..100> => 2
        <200..250> => 3
        <-50..-40> => 4
        _ => 0
    }
}

overlap_ranges = (op:uint8):>int64 => {
    match op {
        <0> => 11
        <1..3> => 22
        <2..5> => 33
        _ => 44
    }
}

u64_bounds = (x:uint64):>int64 => {
    match x {
        <0> => 1
        <1..5> => 2
        <9223372036854775808> => 3
        <18446744073709551615> => 4
        _ => 5
    }
}

main = ():>void => {
    let ops:array<uint8> = [OP_ADD OP_MUL OP_SUB OP_XOR OP_NEG OP_NOP OP_HALT 99]
    let acc:int64 = 10
    loop op in ops {
        acc = step_u8(op acc)
    }
    printl("u8={acc}")

    let csum:int64 = 0
    loop v in [-3..6) {
        csum += classify_i64(v)
    }
    printl("i64={csum}")

    let ssum:int64 = sparse_ranges(-51) + sparse_ranges(-45) * 10 + sparse_ranges(0) * 100 + sparse_ranges(10) * 1000 + sparse_ranges(11) * 10000 + sparse_ranges(100) * 100000 + sparse_ranges(225) * 1000000
    printl("sparse={ssum}")

    let osum:int64 = overlap_ranges(0) + overlap_ranges(2) * 10 + overlap_ranges(4) * 100 + overlap_ranges(9) * 1000
    printl("overlap={osum}")

    let usum:int64 = u64_bounds(0) + u64_bounds(3) * 10 + u64_bounds(uint64(1) << 63) * 100 + u64_bounds(uint64.max) * 1000 + u64_bounds(uint64(999)) * 10000
    printl("u64={usum}")
}
"""
    _assert_default_and_release(
        compiler, tmp_path, 'prange_switch', source,
        'u8=75\ni64=428\nsparse=3201140\noverlap=47531\nu64=54321\n',
    )


def test_write_free_closure_borrow_and_mutating_pin(compiler, tmp_path):
    source = """\
$runtime_checks
Item:type = [k:int64 label:string]

BoxedCmp:type = <T>[
    items:array<T> = []
    less:((T T):>bool & no_effects)

    insert = (v:T):>void => {
        items.push(v)
        let i:int64 = items.length - 1
        loop i >? 0 {
            let p:int64 = (i - 1) // 2
            if less(items[i] items[p]) {
                let tmp = items[i]
                items[i] = items[p]
                items[p] = tmp
                i = p
            } else {
                break
            }
        }
    }
]

MutHolder:type = [
    tag:string = "init"
    cb:((int64):>int64)
]

let g_holder:MutHolder = MutHolder[cb=(x:int64):>int64 => x + 1]

swap_cb = (v:int64):>int64 => {
    let old_tag = g_holder.tag
    g_holder.tag = "replaced"
    g_holder.cb = (x:int64):>int64 => x * 100
    v + old_tag.length
}

main = ():>void => {
    let hi = BoxedCmp<int64>[less=(a:int64 b:int64):>bool & no_effects => a <? b]
    loop x in [9 3 7 1 5 2 8] {
        hi.insert(x)
    }
    printl("int_top={hi.items[0]} len={hi.items.length}")

    let hs = BoxedCmp<Item>[less=(a:Item b:Item):>bool & no_effects =>
        if a.k not=? b.k a.k <? b.k else a.label <? b.label
    ]
    hs.insert(Item[3 "gamma"])
    hs.insert(Item[1 "beta"])
    hs.insert(Item[1 "alpha"])
    hs.insert(Item[2 "delta"])
    printl("str_top={hs.items[0].k}:{hs.items[0].label}")

    # Mutating callback replaces the global holding itself mid-call; closure
    # environment must remain pinned until the active invocation returns.
    let prefix = "captured-env-string"
    g_holder.cb = (x:int64):>int64 => {
        let extra = swap_cb(x)
        extra + prefix.length
    }
    let r1 = g_holder.cb(5)
    let r2 = g_holder.cb(5)
    printl("mut={r1},{r2},{g_holder.tag}")
}
"""
    exe_rel = _assert_default_and_release(
        compiler, tmp_path, 'closure_borrow', source,
        'int_top=1 len=7\nstr_top=1:alpha\nmut=28,500,replaced\n',
    )
    # In release builds, BoxedCmp.insert must not call __rc_dec_test on the
    # write-free `less` comparator field.
    dis = subprocess.run(
        ['objdump', '-d', '--disassemble=insert', str(exe_rel)],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert dis.returncode == 0
    assert '__rc_dec_test' not in dis.stdout, f'unexpected closure release in insert:\n{dis.stdout}'


def test_x64_lea_mask_load_narrowing_and_shrinkwrap(compiler, tmp_path):
    source = """\
$runtime_checks
Entry:type = [a:int64 b:int64 c:int64 d:int64]

fast_guard = (xs:array<int64> idx:int64 flag:int64):>int64 => {
    if flag =? 0 {return idx + 1}
    if idx <? 0 or idx >=? xs.length {return -1}
    let acc:int64 = 0
    loop i in [0..idx + 1) {
        acc += xs[i]
    }
    acc
}

lea_and_masks = (es:array<Entry> raw:array<uint64> idx:int64):>uint64<overflow='wrap'> => {
    if idx <? 0 or idx >=? es.length or idx >=? raw.length {return 0}
    let e = es[idx]
    let v = raw[idx]
    let m8:uint64<overflow='wrap'> = v and 0xFF
    let m16:uint64<overflow='wrap'> = v and 0xFFFF
    let m32:uint64<overflow='wrap'> = v and 0xFFFFFFFF
    # Force high register pressure so masked values span live ranges / spills.
    let s1:uint64<overflow='wrap'> = uint64<overflow='wrap'>(e.a + e.b + 17)
    let s2:uint64<overflow='wrap'> = uint64<overflow='wrap'>(e.b + e.c - 9)
    let s3:uint64<overflow='wrap'> = uint64<overflow='wrap'>((e.c + 5) + (e.d << 2))
    let s4:uint64<overflow='wrap'> = uint64<overflow='wrap'>((e.d + 11) + (idx << 3))
    let p1 = fast_guard([1 2 3 4 5] idx 1)
    let p2 = fast_guard([1 2 3 4 5] idx 0)
    let n8:uint64<overflow='wrap'> = (raw[idx] and 0xFF) + uint64<overflow='wrap'>(uint8<overflow='wrap'>(raw[idx]))
    let n16:uint64<overflow='wrap'> = (raw[idx] and 0xFFFF) + uint64<overflow='wrap'>(uint16<overflow='wrap'>(raw[idx]))
    let n32:uint64<overflow='wrap'> = (raw[idx] and 0xFFFFFFFF) + uint64<overflow='wrap'>(uint32<overflow='wrap'>(raw[idx]))
    m8 + m16 + m32 + s1 + s2 + s3 + s4 + uint64<overflow='wrap'>(p1 + p2) + n8 + n16 + n32
}

main = ():>void => {
    let es:array<Entry> = [
        Entry[10 20 30 40]
        Entry[-5 15 -25 35]
        Entry[100 200 300 400]
    ]
    let raw:array<uint64> = [
        0xFEDCBA9876543210
        0xFFFFFFFFFFFFFFFF
        0x0123456789ABCDEF
    ]
    let r0 = lea_and_masks(es raw 0)
    let r1 = lea_and_masks(es raw 1)
    let r2 = lea_and_masks(es raw 2)
    let g0 = fast_guard([10 20 30] 2 0)
    let g1 = fast_guard([10 20 30] 2 1)
    printl("r0={r0} r1={r1} r2={r2} g={g0},{g1}")
}
"""
    # Compute expected values directly in Python for exact verification:
    def py_case(e, v, idx):
        mask64 = (1 << 64) - 1
        m8 = v & 0xFF
        m16 = v & 0xFFFF
        m32 = v & 0xFFFFFFFF
        s1 = (e[0] + e[1] + 17) & mask64
        s2 = (e[1] + e[2] - 9) & mask64
        s3 = ((e[2] + 5) + (e[3] << 2)) & mask64
        s4 = ((e[3] + 11) + (idx << 3)) & mask64
        p1 = sum([1, 2, 3, 4, 5][:idx + 1])
        p2 = idx + 1
        return (m8 + m16 + m32 + s1 + s2 + s3 + s4 + ((p1 + p2) & mask64) + 2 * m8 + 2 * m16 + 2 * m32) & mask64

    r0 = py_case((10, 20, 30, 40), 0xFEDCBA9876543210, 0)
    r1 = py_case((-5, 15, -25, 35), 0xFFFFFFFFFFFFFFFF, 1)
    r2 = py_case((100, 200, 300, 400), 0x0123456789ABCDEF, 2)
    _assert_default_and_release(
        compiler, tmp_path, 'x64_lea_mask_sw', source,
        f'r0={r0} r1={r1} r2={r2} g=3,60\n',
    )
