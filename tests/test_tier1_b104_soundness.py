"""Soundness rejection and acceptance tests for Tier-1 local prover upgrades:
exactlen unpack invalidation (push/insert/extend/branch/loop), array and fixed
slicing bounds, sum-length facts, le-length array relations, linear length
comparisons, field refinement bounds, chained comparisons, and write-log joins."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

REJECTED = {
    'exactlen_push_unpack': (
        'g = (a:array<int64>):>int64 => {\n'
        '    if a.length not=? 3 return 0\n'
        '    a.push(4)\n'
        '    let [x y z] = a\n'
        '    x + y + z\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        4,
    ),
    'exactlen_insert_unpack': (
        'g = (a:array<int64>):>int64 => {\n'
        '    if a.length not=? 3 return 0\n'
        '    a.insert(4 0)\n'
        '    let [x y z] = a\n'
        '    x + y + z\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        4,
    ),
    'exactlen_extend_unpack': (
        'g = (a:array<int64>):>int64 => {\n'
        '    if a.length not=? 3 return 0\n'
        '    a.extend([4])\n'
        '    let [x y z] = a\n'
        '    x + y + z\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        4,
    ),
    'exactlen_branch_push_unpack': (
        'g = (a:array<int64> flag:bool):>int64 => {\n'
        '    if a.length not=? 3 return 0\n'
        '    if flag { a.push(4) }\n'
        '    let [x y z] = a\n'
        '    x + y + z\n'
        '}\n'
        'main = () => { printl(g([1 2 3] true)) }\n',
        4,
    ),
    'exactlen_loop_push_unpack': (
        'g = (a:array<int64> n:int64):>int64 => {\n'
        '    if a.length not=? 3 return 0\n'
        '    loop i in [0..n) { a.push(i) }\n'
        '    let [x y z] = a\n'
        '    x + y + z\n'
        '}\n'
        'main = () => { printl(g([1 2 3] 1)) }\n',
        4,
    ),
    'slice_negative_upper_bound': (
        'g = (a:array<int64> r:int64):>array<int64> => {\n'
        '    if r >? a.length return []\n'
        '    a[..r)\n'
        '}\n'
        'main = () => { printl(g([1 2 3] -2).length) }\n',
        3,
    ),
    'slice_fixed_negative_upper_bound': (
        'g = (a:array<int64 length=4> r:int64):>array<int64> => {\n'
        '    if r >? 4 return []\n'
        '    a[..r)\n'
        '}\n'
        'main = () => { printl(g([1 2 3 4] -2).length) }\n',
        3,
    ),
    'slice_inverted_bounds': (
        'g = (a:array<int64> lo:int64 hi:int64):>array<int64> => {\n'
        '    if lo <? 0 or hi <? 0 or hi >? a.length return []\n'
        '    a[lo..hi)\n'
        '}\n'
        'main = () => { printl(g([1 2 3] 2 1).length) }\n',
        3,
    ),
    'slice_inclusive_at_length': (
        'g = (a:array<int64> hi:int64):>array<int64> => {\n'
        '    if hi <? 0 or hi >? a.length return []\n'
        '    a[0..hi]\n'
        '}\n'
        'main = () => { printl(g([1 2 3] 3).length) }\n',
        3,
    ),
    'sum_len_push_rhs_invalidates': (
        'g = (src:array<int64> raw:array<int64> at:int64):>int64 => {\n'
        '    if at <? 0 or at + raw.length >? src.length return 0\n'
        '    raw.push(99)\n'
        '    let t:int64 = 0\n'
        '    loop k in [0..raw.length) { t += src[at + k] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2] [10 20] 0)) }\n',
        5,
    ),
    'sum_len_clear_src_invalidates': (
        'g = (src:array<int64> raw:array<int64> at:int64):>int64 => {\n'
        '    if at <? 0 or at + raw.length >? src.length return 0\n'
        '    src.clear()\n'
        '    let t:int64 = 0\n'
        '    loop k in [0..raw.length) { t += src[at + k] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2] [10 20] 0)) }\n',
        5,
    ),
    'sum_len_inc_at_invalidates': (
        'g = (src:array<int64> raw:array<int64> at:int64):>int64 => {\n'
        '    if at <? 0 or at + raw.length >? src.length return 0\n'
        '    at += 1\n'
        '    let t:int64 = 0\n'
        '    loop k in [0..raw.length) { t += src[at + k] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2] [10 20] 0)) }\n',
        5,
    ),
    'lelen_push_lhs_invalidates': (
        'g = (a:array<int64> b:array<int64>):>int64 => {\n'
        '    if a.length not=? b.length return 0\n'
        '    a.push(99)\n'
        '    let t:int64 = 0\n'
        '    loop i in [0..a.length) { t += b[i] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2] [3 4])) }\n',
        5,
    ),
    'lelen_clear_rhs_invalidates': (
        'g = (a:array<int64> b:array<int64>):>int64 => {\n'
        '    if a.length not=? b.length return 0\n'
        '    b.clear()\n'
        '    let t:int64 = 0\n'
        '    loop i in [0..a.length) { t += b[i] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2] [3 4])) }\n',
        5,
    ),
    'lelen_branch_push_lhs_invalidates': (
        'g = (a:array<int64> b:array<int64> flag:bool):>int64 => {\n'
        '    if a.length not=? b.length return 0\n'
        '    if flag { a.push(99) }\n'
        '    let t:int64 = 0\n'
        '    loop i in [0..a.length) { t += b[i] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2] [3 4] true)) }\n',
        5,
    ),
    'if_join_string_reassign_kills_len': (
        'g = (s:string flag:bool):>string => {\n'
        '    let i:int64 = 0\n'
        '    if i >=? s.length return ""\n'
        '    if flag { s = "" }\n'
        '    s[i]\n'
        '}\n'
        'main = () => { printl(g("abc" true)) }\n',
        5,
    ),
    'len_lin_off_by_one': (
        'g = (data:array<uint8> stop:int64):>uint8 => {\n'
        '    if stop <? 0 or stop >? data.length - 1 return 0\n'
        '    data[stop + 1]\n'
        '}\n'
        'main = () => { printl(g([1 2 3] 2)) }\n',
        3,
    ),
    'if_join_lower_rel_broken_on_else': (
        'g = (a:array<int64> lo:int64 hi:int64 flag:bool):>array<int64> => {\n'
        '    if lo <? 0 or hi <? 0 or hi >? a.length return []\n'
        '    if flag { hi = lo }\n'
        '    a[lo..hi)\n'
        '}\n'
        'main = () => { printl(g([1 2 3] 2 1 false).length) }\n',
        4,
    ),
}

ACCEPTED = {
    'exactlen_unpack_ok': (
        'g = (a:array<int>):>int => {\n'
        '    if a.length not=? 3 return 0\n'
        '    let [x y z] = a\n'
        '    x + y + z\n'
        '}\n'
        'main = () => { printl(g([10 20 30])) }\n',
        '60',
    ),
    'clamp_slice_ok': (
        'g = (a:array<uint8> n:int64):>int64 => {\n'
        '    let b = a[$clamp n..]\n'
        '    b.length\n'
        '}\n'
        'main = () => { printl(g([1 2 3 4] 2)) }\n',
        '2',
    ),
    'sum_len_ok': (
        'g = (src:array<int> raw:array<int> at:int64):>int => {\n'
        '    if at <? 0 or at + raw.length >? src.length return 0\n'
        '    let t = 0\n'
        '    loop k in [0..raw.length) { t += src[at + k] + raw[k] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3 4] [10 20] 1)) }\n',
        '35',
    ),
    'lelen_ok': (
        'g = (a:array<int> b:array<int>):>int => {\n'
        '    if a.length not=? b.length return 0\n'
        '    let t = 0\n'
        '    loop i in [0..a.length) { t += a[i] + b[i] }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3] [10 20 30])) }\n',
        '66',
    ),
    'len_lin_ok': (
        'g = (data:array<uint8> stop:int64):>int64 => {\n'
        '    if stop <? 0 or stop >? data.length - 2 return 0\n'
        '    int64(data[stop]) + int64(data[stop + 1])\n'
        '}\n'
        'main = () => { printl(g([1 2 3 4] 2)) }\n',
        '7',
    ),
    'field_refinement_ok': (
        'Head:type = [stop:int64<(>=? 0)>]\n'
        'need_nonneg = (x:int64<(>=? 0)>):>int => x + 1\n'
        'g = (h:Head):>int => need_nonneg(h.stop)\n'
        'main = () => { printl(g(Head[5])) }\n',
        '6',
    ),
    'chained_cmp_ok': (
        'g = (text:string):>int64<(>=? 0)> => {\n'
        '    let v:int64<(>=? 0)> = 0\n'
        '    loop b in (text as array<uint8>) {\n'
        '        if not (0x30 <=? b <=? 0x39) or v >? 99999 return v\n'
        '        v = v * 10 + (int64(b) - 0x30)\n'
        '    }\n'
        '    v\n'
        '}\n'
        'main = () => { printl(g("42")) }\n',
        '42',
    ),
}


@pytest.mark.parametrize('name', sorted(REJECTED))
def test_tier1_b104_rejected(compiler, tmp_path, name):
    source, line = REJECTED[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    out = tmp_path / name
    res = subprocess.run(
        [str(compiler), 'build', str(path), '-o', str(out)],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert res.returncode != 0, (
        f'{name} should be rejected statically; stdout={res.stdout!r} stderr={res.stderr!r}'
    )
    assert f':{line}:' in res.stderr, f'expected error on line {line}; got:\n{res.stderr}'


@pytest.mark.parametrize('name', sorted(ACCEPTED))
def test_tier1_b104_accepted(compiler, tmp_path, name):
    source, expected = ACCEPTED[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    out = tmp_path / name
    res = subprocess.run(
        [str(compiler), '--internal-proof-check', 'build', str(path), '-o', str(out)],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert res.returncode == 0, f'{name} should compile cleanly; stderr={res.stderr!r}'
    run = subprocess.run([str(out)], capture_output=True, text=True, timeout=patience(10))
    assert run.returncode == 0, f'{name} crashed: {run.stderr!r}'
    assert run.stdout.strip() == expected
