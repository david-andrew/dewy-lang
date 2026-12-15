"""Focused regression tests for Batch 79 optimizations:
- Lazy per-call vsave stack frames (x_lazy_vsave_frame) with flag-preserving
  RSP restoration, unwind backtraces, and integer compare RAX temporaries.
- Hand-tuned --release x64 fast bodies for lib/core/rt.jo's __arr_new_raw,
  __arr_grow_more, __arr_push_slot, and __arr_resize across all element sizes,
  freelist/slab-bump/big-block paths, zero-fill correctness, panics/backtraces,
  multi-threaded allocation, `$allocator` arena fallback, and worker determinism.
- Fact boolean-bound / dead-assume fast paths and exact_prep_rec fast paths.
"""
import hashlib
import os
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout, check_workers=False):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        env = os.environ.copy()
        env['DEWY_EMIT_WORKERS'] = '1'
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, env=env, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    if check_workers:
        rel_w4 = tmp_path / f'{name}_rel_w4'
        env = os.environ.copy()
        env['DEWY_EMIT_WORKERS'] = '4'
        built = subprocess.run(
            [compiler, 'build', '--release', src, '-o', rel_w4],
            capture_output=True, text=True, env=env, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
        h1 = hashlib.sha256(rel_bin.read_bytes()).hexdigest()
        h4 = hashlib.sha256(rel_w4.read_bytes()).hexdigest()
        assert h1 == h4, f'DEWY_EMIT_WORKERS=1 != 4 for {name}'
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout
    return rel_bin


def test_lazy_vsave_frame_flags_and_backtraces(compiler, tmp_path):  # noqa: F811
    code = '''$runtime_checks

helper_zero = (x:int64):>int64 => {
    if x <? -999999 { return helper_zero(0) }
    if x % 3 =? 0 { 0 } else { x - 7 }
}

helper_mix = (a:int64 b:int64 c:int64):>int64 => {
    if a <? -999999 { return helper_mix(0 0 0) }
    a * 5 + b * 3 - c
}

# Only conditional calls, live values across calls, and comparisons of call results
lazy_cond_flags = (n:int64 a:int64 b:int64 c:int64 d:int64):>int64 => {
    if n =? 0 { return a + b + c + d }
    if n =? 1 {
        if helper_zero(a) =? 0 { return b * 10 + c + d }
        return a + b + c + d
    }
    if n =? 2 {
        let r:int64 = helper_mix(a b c)
        if r <? 0 { return d - r }
        return r + a + b + c + d
    }
    if n =? 3 {
        if helper_zero(a + 1) not=? 0 {
            let t:int64 = helper_mix(b c d)
            return t + a
        }
        return a - b
    }
    let cmp1:bool = a <? b
    let cmp2:bool = c <=? d
    let cmp3:bool = a not=? d
    let acc:int64 = if cmp1 { 100 } else { 0 }
    let acc2:int64 = acc + (if cmp2 { 20 } else { 0 }) + (if cmp3 { 3 } else { 0 })
    acc2
}

lazy_panic_callee = (xs:array<int64> idx:int64):>int64 => {
    if idx <? -999999 { return lazy_panic_callee(xs 0) }
    xs[idx]
}

lazy_panic_caller = (xs:array<int64> flag:int64 a:int64 b:int64):>int64 => {
    if flag =? 0 { return a + b }
    let v:int64 = lazy_panic_callee(xs flag)
    v + a * 3 + b * 7
}

main = (args:array<string>):>void => {
    if args.length >? 1 and args[1] =? "boom" {
        let xs:array<int64> = [10 20 30]
        printl("{lazy_panic_caller(xs 9 4 5)}")
        return
    }
    let s:int64 = 0
    s += lazy_cond_flags(0 1 2 3 4)
    s += lazy_cond_flags(1 6 7 8 9)
    s += lazy_cond_flags(1 5 7 8 9)
    s += lazy_cond_flags(2 1 2 100 5)
    s += lazy_cond_flags(2 4 5 1 6)
    s += lazy_cond_flags(3 5 2 3 4)
    s += lazy_cond_flags(4 1 2 3 4)
    s += lazy_cond_flags(4 9 2 8 4)
    printl("{s}")
}
'''
    rel_bin = _build_and_compare(compiler, tmp_path, 'lazy_vsave', code, '399', check_workers=True)
    boom = subprocess.run([rel_bin, 'boom'], capture_output=True, text=True, timeout=patience(15))
    assert boom.returncode != 0
    err = boom.stderr
    assert 'lazy_panic_callee' in err, err
    assert 'lazy_panic_caller' in err, err


def test_release_rt_arr_fast_bodies_all_sizes_and_paths(compiler, tmp_path):  # noqa: F811
    code = '''$runtime_checks

S12:type = [a:int32 b:int32 c:int32]
S16:type = [a:int64 b:int64]
S24:type = [a:int64 b:int64 c:int64]
S32:type = [a:int64 b:int64 c:int64 d:int64]
S48:type = [a:int64 b:int64 c:int64 d:int64 e:int64 f:int64]

check_u8 = ():>int64 => {
    let xs:array<uint8> = []
    loop i in [0..500) { xs.push(uint8<overflow='wrap'>(i * 7 + 3)) }
    let s:int64 = 0
    loop i in [0..500) { s += int64(xs[i]) }
    # Resize shrink, in-place regrow, and grow past cap
    xs.resize(20)
    xs.resize(60)
    loop i in [20..60) { if xs[i] not=? uint8(0) { panic("u8 regrow nonzero") } }
    xs.resize(1200)
    loop i in [60..1200) { if xs[i] not=? uint8(0) { panic("u8 big grow nonzero") } }
    s + xs.length
}

check_i32 = ():>int64 => {
    let xs:array<int32> = []
    loop i in [0..300) { xs.push(int32(i * 11 - 5)) }
    let s:int64 = 0
    loop i in [0..300) { s += int64(xs[i]) }
    s
}

check_i64_and_big = ():>int64 => {
    let xs:array<int64> = []
    # Cross 256 KB small->big threshold (32768 int64 = 262144 bytes) and grow again via __grow_big
    loop i in [0..70000) { xs.push(i) }
    let s:int64 = xs[0] + xs[32767] + xs[32768] + xs[69999] + xs.length
    # Dirty freelist reuse then resize from null must zero every element
    loop round in [0..8) {
        let dirty:array<int64> = []
        loop j in [0..24) { dirty.push(999999 + j + round) }
        s += dirty[23] - dirty[23]
    }
    let z:array<int64> = []
    z.resize(24)
    loop j in [0..24) { if z[j] not=? 0 { panic("freelist resize nonzero") } }
    # Resize null to 0 stays empty
    let empty:array<int64> = []
    empty.resize(0)
    if empty.length not=? 0 { panic("empty resize nonzero len") }
    # Resize null to big (>256 KB)
    let big:array<int64> = []
    big.resize(40000)
    if big[0] not=? 0 or big[39999] not=? 0 { panic("big resize nonzero") }
    big[39999] = 77
    big.resize(70000)
    if big[39999] not=? 77 or big[40000] not=? 0 or big[69999] not=? 0 { panic("big regrow bad") }
    s + big[39999]
}

check_structs = ():>int64 => {
    let a12:array<S12> = []
    let a16:array<S16> = []
    let a24:array<S24> = []
    let a32:array<S32> = []
    let a48:array<S48> = []
    loop i in [0..150) {
        a12.push(S12[int32(i) int32(i + 1) int32(i + 2)])
        a16.push(S16[i i * 2])
        a24.push(S24[i i * 2 i * 3])
        a32.push(S32[i i * 2 i * 3 i * 4])
        a48.push(S48[i i + 1 i + 2 i + 3 i + 4 i + 5])
    }
    # Test resize on odd element size (12, 24, 48) including dirty freelist & slab bump
    let r12:array<S12> = []
    r12.resize(37)
    loop i in [0..37) {
        if r12[i].a not=? int32(0) or r12[i].b not=? int32(0) or r12[i].c not=? int32(0) { panic("r12 nonzero") }
    }
    let r24:array<S24> = []
    r24.resize(19)
    r24[5] = S24[1 2 3]
    r24.resize(90)
    if r24[5].c not=? 3 or r24[89].c not=? 0 { panic("r24 bad") }
    let r48:array<S48> = []
    r48.resize(15)
    loop i in [0..15) { if r48[i].f not=? 0 { panic("r48 nonzero") } }
    let sum:int64 = int64(a12[149].c) + a16[149].b + a24[149].c + a32[149].d + a48[149].f
    sum
}

trigger_neg_resize = (n:int64):>void => {
    if n <? -999999 { trigger_neg_resize(0); return }
    let xs:array<int64> = [1 2 3]
    xs.resize(n)
}

trigger_huge_reserve = (n:int64):>void => {
    if n <? -999999 { trigger_huge_reserve(0); return }
    let xs:array<int64> = []
    xs.reserve(n)
}

main = (args:array<string>):>void => {
    if args.length >? 1 and args[1] =? "neg_resize" {
        trigger_neg_resize(-5)
        return
    }
    if args.length >? 1 and args[1] =? "huge_reserve" {
        trigger_huge_reserve(4611686018427387904)
        return
    }
    let r1:int64 = check_u8()
    let r2:int64 = check_i32()
    let r3:int64 = check_i64_and_big()
    let r4:int64 = check_structs()
    printl("{r1} {r2} {r3} {r4}")
}
'''
    rel_bin = _build_and_compare(
        compiler, tmp_path, 'rt_arr_fast', code,
        '63918 491850 205611 1646', check_workers=True,
    )
    # Verify negative resize panic & backtrace
    neg = subprocess.run([rel_bin, 'neg_resize'], capture_output=True, text=True, timeout=patience(15))
    assert neg.returncode != 0
    assert 'resize to a negative length' in neg.stderr, neg.stderr
    assert 'trigger_neg_resize' in neg.stderr, neg.stderr
    # Verify huge array allocation overflow panic (__arr_bytes_check) & backtrace
    huge = subprocess.run([rel_bin, 'huge_reserve'], capture_output=True, text=True, timeout=patience(15))
    assert huge.returncode != 0
    assert 'array is too large' in huge.stderr, huge.stderr
    assert 'trigger_huge_reserve' in huge.stderr, huge.stderr


def test_release_rt_arr_fast_bodies_threads_and_arenas(compiler, tmp_path):  # noqa: F811
    mt_code = '''$runtime_checks

T24:type = [x:int64 y:int64 z:int64]

worker = (seed:int64):>int64 => {
    let a:array<int64> = []
    let b:array<T24> = []
    let c:array<uint8> = []
    c.resize(64)
    loop i in [0..400) {
        a.push(seed + i)
        b.push(T24[i seed i + seed])
    }
    a.resize(500)
    if a[499] not=? 0 or c[63] not=? uint8(0) { panic("mt zero bad") }
    a[399] + b[399].z
}

main = ():>void => {
    concurrent {
        let t1 = spawn worker(10)
        let t2 = spawn worker(20)
        let t3 = spawn worker(30)
    }
    let v1:int64 = if t1 is? int64 { t1 } else { -1 }
    let v2:int64 = if t2 is? int64 { t2 } else { -1 }
    let v3:int64 = if t3 is? int64 { t3 } else { -1 }
    let total:int64 = v1 + v2 + v3 + worker(40)
    printl("{total}")
}
'''
    _build_and_compare(compiler, tmp_path, 'rt_arr_mt', mt_code, '3392', check_workers=True)

    arena_code = '''$runtime_checks

main = ():>void => {
    let scratch = Arena[]
    let total:int64 = $allocator(@scratch) {
        let xs:array<int64> = []
        loop i in [0..200) { xs.push(i * 3) }
        xs.resize(250)
        if xs[249] not=? 0 { panic("arena resize nonzero") }
        xs[199] + xs.length
    }
    scratch.reset()
    printl("{total}")
}
'''
    _build_and_compare(compiler, tmp_path, 'rt_arr_arena', arena_code, '847', check_workers=True)
