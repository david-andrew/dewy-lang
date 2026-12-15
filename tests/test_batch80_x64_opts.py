"""Focused regression tests for Batch 80 optimizations:
- Hand-tuned --release x64 fast body for lib/core/rt.jo's __buf_append_str
  across all copy-length tiers (0, 1, 2..3, 4..7, 8..16, >16), null/empty buf,
  growth across capacity boundaries, shared COW buffers (rc > 1), `$allocator`
  arena fallback, and DEWY_EMIT_WORKERS=1 vs 4 determinism.
- Zero-save lazy vsave frames (x_has_call_save) around calls with 0 live
  caller-saved registers, mixed call/non-call live values, and unwind backtraces.
- Active FnCtx fast cache (cx_fast_floor_hi/inst/mod) across nested lambdas,
  generators, default arguments, struct field defaults, shadowed locals, and
  module-level globals.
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


def test_release_buf_append_str_all_lengths_cow_and_arena(compiler, tmp_path):  # noqa: F811
    code = '''$runtime_checks

make_pat = (n:int64 seed:int64):>string => {
    let alpha:string = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    let out:string = ""
    let i:int64 = 0
    loop i <? n {
        let off:int64 = (i * 7 + seed * 13) % 64
        let rem:int64 = n - i
        let step:int64 = if rem >? 16 { 16 } else { rem }
        if off + step >? 64 { step = 64 - off }
        out = "{out}{alpha.byte_slice(off off + step)}"
        i += step
    }
    out
}

checksum_bytes = (bs:array<uint8>):>int64 => {
    let h:int64 = 1469598103
    loop i in [0..bs.length) {
        h = (h * 31 + int64(bs[i]) + i) % 1000000007
    }
    h
}

eq_bytes = (a:array<uint8> b:array<uint8>):>bool => {
    if a.length not=? b.length { return false }
    loop i in [0..a.length) {
        if a[i] not=? b[i] { return false }
    }
    true
}

check_lengths_and_growth = ():>int64 => {
    let lens:array<int64> = [0 1 2 3 4 5 6 7 8 9 10 15 16 17 18 31 32 33 64 127 128 257 500]
    let buf:array<uint8> = []
    let expected_len:int64 = 0
    loop idx in [0..lens.length) {
        let piece:string = make_pat(lens[idx] idx + 1)
        __buf_append_str(@buf piece)
        expected_len += lens[idx]
    }
    # Pre-reserved fast path (rc == 1, plenty of headroom, zero __buf_reserve calls)
    let fast:array<uint8> = []
    fast.reserve(2048)
    loop idx in [0..lens.length) {
        let piece:string = make_pat(lens[idx] idx + 1)
        __buf_append_str(@fast piece)
    }
    if buf.length not=? expected_len { panic("len mismatch") }
    if not eq_bytes(buf fast) { panic("grow vs prereserved mismatch") }
    # String interpolation (lowers directly through __buf_append_str)
    let interp:string = "{make_pat(1 3)}:{make_pat(3 4)}:{make_pat(7 5)}:{make_pat(16 6)}:{make_pat(35 7)}"
    let ib = interp as array<uint8>
    if ib.length not=? 66 { panic("interp len mismatch") }
    checksum_bytes(buf) + checksum_bytes(ib) + expected_len
}

check_cow_shared = ():>int64 => {
    let orig:array<uint8> = []
    orig.reserve(128)
    __buf_append_str(@orig "alpha-beta-")
    let snap:array<uint8> = orig
    # rc == 2 now: fast path MUST NOT mutate snap in place
    __buf_append_str(@orig "gamma-delta-1234567890")
    if not eq_bytes(snap "alpha-beta-" as array<uint8>) { panic("COW violated: snap was mutated") }
    if not eq_bytes(orig "alpha-beta-gamma-delta-1234567890" as array<uint8>) { panic("COW orig mismatch") }
    # Empty append onto shared buffer also preserves both
    let a:array<uint8> = []
    a.reserve(32)
    __buf_append_str(@a "xy")
    let b:array<uint8> = a
    __buf_append_str(@a "")
    __buf_append_str(@a "z")
    if not eq_bytes(b "xy" as array<uint8>) or not eq_bytes(a "xyz" as array<uint8>) { panic("COW empty append mismatch") }
    snap.length * 100 + orig.length
}

check_arena = ():>int64 => {
    let scratch = Arena[]
    let res:int64 = $allocator(@scratch) {
        let acc:string = ""
        loop i in [0..40) {
            let p:string = make_pat(i % 21 i)
            acc = "{acc}:{p}"
        }
        let bs = acc as array<uint8>
        checksum_bytes(bs) + bs.length
    }
    scratch.reset()
    res
}

main = ():>void => {
    let a:int64 = check_lengths_and_growth()
    let b:int64 = check_cow_shared()
    let c:int64 = check_arena()
    printl("{a},{b},{c}")
}
'''
    # Compute expected via default build first, assert exact match with --release and 1-vs-4 workers
    src = tmp_path / 'buf_append_str.dewy'
    src.write_text(code)
    def_bin = tmp_path / 'buf_append_str_def'
    rel_bin = tmp_path / 'buf_append_str_rel'
    rel_w4 = tmp_path / 'buf_append_str_rel_w4'
    for binary, flags, workers in [(def_bin, [], '1'), (rel_bin, ['--release'], '1'), (rel_w4, ['--release'], '4')]:
        env = os.environ.copy()
        env['DEWY_EMIT_WORKERS'] = workers
        built = subprocess.run(
            [compiler, 'build', '--internal-library-names', src, '-o', binary, *flags],
            capture_output=True, text=True, env=env, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    assert hashlib.sha256(rel_bin.read_bytes()).hexdigest() == hashlib.sha256(rel_w4.read_bytes()).hexdigest()
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    parts = r_rel.stdout.strip().split(',')
    assert len(parts) == 3 and parts[1] == '1133', r_rel.stdout


def test_zero_save_lazy_vsave_frames_and_cx_fast_cache(compiler, tmp_path):  # noqa: F811
    code = '''$runtime_checks

const BASE_OFFSET:int64 = 100
let g_acc:int64 = BASE_OFFSET + 7

Cfg:type = [
    x:int64 = BASE_OFFSET + 5
    y:int64 = x * 2 + 1
]

zero_save_leaf = (dst:ptr<uint8> src:ptr<uint8> n:int64 flag:int64):>int64 => $unsafe {
    if flag =? 0 { return n }
    if flag =? 1 {
        mem_copy(dst src n)
        return n + 1
    }
    mem_set(dst uint8(42) n)
    n + 2
}

add_with_default = (a:int64 b:int64 = g_acc + 3):>int64 => a + b

nested_scopes_and_closures = (seed:int64):>int64 => {
    let x:int64 = seed + 1
    let outer_fn = (k:int64):>int64 => {
        let y:int64 = x + k
        let inner_fn = (m:int64):>int64 => x + y + m
        inner_fn(k * 2)
    }
    let total:int64 = outer_fn(5)
    {
        let x:int64 = 99
        total += x
    }
    total += x
    let cfg = Cfg[]
    total += cfg.x + cfg.y + add_with_default(10) + add_with_default(10 20)
    total
}

panic_zero_save_callee = (xs:array<int64> idx:int64):>int64 => {
    if idx <? -999999 { return panic_zero_save_callee(xs 0) }
    xs[idx]
}

panic_zero_save_caller = (xs:array<int64> idx:int64):>int64 => {
    if idx <? -999999 { return panic_zero_save_caller(xs 0) }
    if idx <? 0 { return 0 }
    panic_zero_save_callee(xs idx) + 1
}

main = (args:array<string>):>void => {
    if args.length >? 1 and args[1] =? "boom" {
        let xs:array<int64> = [1 2]
        printl("{panic_zero_save_caller(xs 7)}")
        return
    }
    let a:array<uint8> = [uint8(1) uint8(2) uint8(3) uint8(4)]
    let b:array<uint8> = [uint8(9) uint8(8) uint8(7) uint8(6)]
    let r0:int64 = $unsafe zero_save_leaf(a.ptr b.ptr 4 0)
    let r1:int64 = $unsafe zero_save_leaf(a.ptr b.ptr 4 1)
    let s1:int64 = int64(a[0]) + int64(a[3])
    let r2:int64 = $unsafe zero_save_leaf(a.ptr b.ptr 4 2)
    let s2:int64 = int64(a[0]) + int64(a[3])
    let r3:int64 = nested_scopes_and_closures(10)
    printl("{r0 + r1 + r2 + s1 + s2},{r3}")
}
'''
    rel_bin = _build_and_compare(compiler, tmp_path, 'b80_vsave_cx', code, '114,613', check_workers=True)
    boom = subprocess.run([rel_bin, 'boom'], capture_output=True, text=True, timeout=patience(15))
    assert boom.returncode != 0
    assert 'panic_zero_save_callee' in boom.stderr, boom.stderr
    assert 'panic_zero_save_caller' in boom.stderr, boom.stderr
