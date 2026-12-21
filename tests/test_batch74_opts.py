"""Focused regression tests for Batch 74 optimizations:
- Self-recursive slow-path cold_leaf inlining (can == 1, cold_max = 32)
- Call-site-budget release inlining (can == 6 few-caller cold_leaf and
  single-caller non-address-taken leaf/cold_leaf with faddr tracking)
- Fixed-width 15-byte single-lazy-name records in PRELUDE_SCAN_SPEC,
  lazy su_name_at tracking, and modified-prelude scan_source fallback.
"""
import os
import shutil
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F811 (fixture)
from tools.compiler import gen_prelude_index
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout, env=None):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, timeout=patience(60), env=env,
        )
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout


def test_release_inliner_selfrec_cold_leaf_and_call_sites(compiler, tmp_path):  # noqa: F811
    code = '''
# Self-recursive slow path called from a small loop-free wrapper (can == 1 selfrec cold_leaf)
chase_slow = (links:array<int64> i:int64):>int64 => {
    $runtime_checks
    let nxt = links[i]
    if nxt <? 0 { return i }
    chase_slow(links nxt)
}

chase_fast = (links:array<int64> i:int64):>int64 => {
    $runtime_checks
    if i <? 0 or i >=? links.length { return -1 }
    if links[i] <? 0 { return i }
    chase_slow(links links[i])
}

# Larger loop-free cold_leaf wrapper (can == 6) with few call sites
cold_fallback = (x:int64):>int64 => {
    $runtime_checks
    if x <=? 1 { return 1 }
    x + cold_fallback(x - 1)
}

cold_wrapper = (x:int64 y:int64 z:int64):>int64 => {
    $runtime_checks
    let a = x * 3 + 1
    let b = y * 5 - 2
    let c = z * 7 + 3
    if a <? 0 { return cold_fallback(-a) }
    if b <? 0 { return cold_fallback(-b) }
    if c <? 0 { return cold_fallback(-c) }
    let d = a + b + c
    if d >? 10000 { return cold_fallback(10) }
    d + (a xor b) + (b xor c)
}

# Single-caller leaf (cs == 1, non-address-taken)
single_caller_leaf = (a:int64 b:int64 c:int64 d:int64):>int64 => {
    $runtime_checks
    let t0 = a + b
    let t1 = c + d
    let t2 = t0 * 3 - t1 * 2
    let t3 = (t2 xor a) + (t0 xor c)
    if t3 <? 0 { return -t3 + 1 }
    t3 + t1
}

# Address-taken single-caller leaf (faddr must keep symbol callable indirectly)
addr_taken_leaf = (x:int64):>int64 => {
    $runtime_checks
    let a = x * 2 + 5
    let b = a * 3 - 7
    if b <? 0 { return -b }
    b + x
}

apply_fn = (f:<(int64):>int64> x:int64):>int64 => {
    $runtime_checks
    f(x)
}

# Mutual recursion must remain safe in release inlining
even_step = (n:int64):>int64 => {
    $runtime_checks
    if n <=? 0 { return 1 }
    odd_step(n - 1)
}

odd_step = (n:int64):>int64 => {
    $runtime_checks
    if n <=? 0 { return 0 }
    even_step(n - 1)
}

run_driver = (n:int64):>int64 => {
    $runtime_checks
    let links:array<int64> = [-1 0 1 2 -1 4 5]
    let acc:int64 = 0
    acc += chase_fast(links 0)
    acc += chase_fast(links 3)
    acc += chase_fast(links 6)
    acc += chase_fast(links 99)
    acc += cold_wrapper(n 2 3)
    acc += cold_wrapper(-2 4 5)
    acc += cold_wrapper(1 -1 2)
    acc += single_caller_leaf(n 7 11 13)
    let fn_ref:<(int64):>int64> = @addr_taken_leaf
    acc += addr_taken_leaf(n)
    acc += apply_fn(@fn_ref n + 1)
    acc += even_step(10) * 100 + odd_step(11) * 10
    acc
}

print(run_driver(5))
'''
    # Expected: compute directly via the exact same arithmetic
    # chase: 0 + 0 + 4 + (-1) = 3
    # cold_wrapper(5,2,3): a=16,b=8,c=24,d=48 -> 48 + (16^8=24) + (8^24=16) = 88
    # cold_wrapper(-2,4,5): a=-5 -> cold_fallback(5) = 15
    # cold_wrapper(1,-1,2): a=4,b=-7 -> cold_fallback(7) = 28
    # single_caller_leaf(5,7,11,13): t0=12,t1=24,t2=36-48=-12,t3=(-12^5=-15)+(12^11=7)=-8 -> 9
    # addr_taken_leaf(5): a=15,b=38 -> 43
    # apply_fn(addr_taken_leaf, 6): a=17,b=44 -> 50
    # even_step(10)*100 + odd_step(11)*10 = 110
    # sum = 3 + 88 + 15 + 28 + 9 + 43 + 50 + 110 = 346
    _build_and_compare(compiler, tmp_path, 'b74_inliner', code, '346')


def test_prelude_fast_scan_index_and_lazy_std(compiler, tmp_path):  # noqa: F811
    # Verify PRELUDE_SCAN_SPEC in compiler/prelude.dewy is fresh and valid.
    source = (ROOT / 'compiler/prelude.dewy').read_text(encoding='utf-8')
    gen_prelude_index.check(ROOT, source)

    # Exercise eager core/std symbols (fast 15-byte records, track_names=false)
    # AND optional std files loaded mid-check (track_names=true, cs_invalidate_deferred).
    code = '''
$runtime_checks
let xs:array<int64> = [3 1 4]
xs.push(1)
let s = "hello-dewy"
let ok = s.startswith("hello") and s.endswith("dewy")
let enc = base64_encode("abc" as array<uint8>)
let dec = base64_decode(enc)
let dlen = if dec not=? none { dec.length } else { -1 }
let j = parse_json(r'{"k":42}')
let kv = if j is? Json { j.get("k").as_int() ?? -1 } else { -1 }
let h = sha256("dewy")
print("{xs.length}:{ok}:{enc}:{dlen}:{kv}:{h.length}")
'''
    _build_and_compare(compiler, tmp_path, 'b74_prelude_lazy', code, '4:true:YWJj:3:42:64')


def test_prelude_fast_scan_modified_file_fallback(compiler, tmp_path):  # noqa: F811
    # Modifying a prelude file under DEWY_CORE_LIB must invalidate its hash in
    # PRELUDE_SCAN_SPEC and fall back cleanly to scan_source().
    lib_copy = tmp_path / 'lib'
    shutil.copytree(ROOT / 'lib', lib_copy)
    ov = lib_copy / 'core' / 'overflow.jo'
    ov.write_text(
        ov.read_text(encoding='utf-8')
        + '\nb74_custom_overflow_probe = (x: int) -> int:\n    return x + 77\n',
        encoding='utf-8',
    )
    b64 = lib_copy / 'std' / 'base64.jo'
    b64.write_text(
        b64.read_text(encoding='utf-8')
        + '\nb74_custom_b64_probe = (x: int) -> int:\n    return x * 3 + 1\n',
        encoding='utf-8',
    )
    env = dict(os.environ)
    env['DEWY_CORE_LIB'] = str(lib_copy)
    code = '''
$runtime_checks
let a = b74_custom_overflow_probe(23)
let enc = base64_encode("hi" as array<uint8>)
let b = b74_custom_b64_probe(10)
print("{a}:{enc}:{b}")
'''
    _build_and_compare(compiler, tmp_path, 'b74_prelude_fallback', code, '100:aGk=:31', env=env)


def test_release_inliner_preserves_failure_frame(compiler, tmp_path):  # noqa: F811
    # Call-site-budget inlining must preserve explicit failure frames (c == 1 /
    # checked arithmetic) so release panic backtraces retain the failing helper.
    code = '''
Boxed:type = [cap:array<bool> items:dict<string int64<(<? cap.length)>>]

checked_put = (@b:Boxed k:string v:int64):>void => {
    $runtime_checks
    b.items[k] = v
}

main = ():>void => {
    let b:Boxed = [cap=[false false] items=[]]
    checked_put(@b "ok" 1)
    checked_put(@b "bad" 2)
}
'''
    src = tmp_path / 'b74_fail_frame.dewy'
    src.write_text(code)
    rel_bin = tmp_path / 'b74_fail_frame_rel'
    built = subprocess.run(
        [compiler, 'build', src, '-o', rel_bin, '--release'],
        capture_output=True, text=True, timeout=patience(60),
    )
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert run.returncode == 101, run.stdout + run.stderr
    assert 'in checked_put (' in run.stderr, run.stderr
    assert 'called from main (' in run.stderr, run.stderr
