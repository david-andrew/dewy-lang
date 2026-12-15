"""Focused regression tests for Batch 68 optimizations:
- Direct x86-64 emitters for core runtime/map/str/math primitives (Wave 68-28):
  __size_class, __alloc_size, __alloc_z, __alloc_slow, __free, __grow_alloc,
  __arr_bytes, __arr_grow_more, __arr_push_slot, __mem_eq, __str_eq, __str_cmp,
  find_byte, __hk_mum, __hk_bytes, max
- Facts loop self-row widening, slice prep pool/skips, and COW-clone cleanup
  (Waves 68-8, 68-22, 68-23, 68-27)
- Safe path walk fast-path skips & UT_L_FIXED, baseline fixed comprehensions &
  managed returns, immortal interned string slabs, and checker call/lookup fast paths
"""
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare_default_vs_release(compiler, tmp_path, name, code, expected_stdout):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run([compiler, 'build', src, '-o', binary, *flags],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout


def test_direct_rt_string_mem_and_find_byte_edges(compiler, tmp_path):  # noqa: F811
    (tmp_path / 'raw_str.jo').write_text('raw_str = (b: u8[]) -> str: str_from_bytes(b)\n')
    code = '''
$runtime_checks
from p"raw_str.jo" import raw_str
from p"@lib/core/str.jo" import find_byte

make_str=(n:int64 seed:int64):>string=>{
    let bs:array<uint8>=[]
    loop i in [0..n) {
        bs.push(uint8((i * 13 + seed) % 251))
    }
    raw_str(bs)
}

main=():>void=>{
    let eq_ok:int64=0
    let ne_ok:int64=0
    let cmp_sum:int64=0
    let lens:array<int64>=[0 1 2 3 4 5 7 8 9 15 16 17 24 31 32 33 47 48 49 63 64 70]
    let nil_s:string=""
    if nil_s =? make_str(0 0) {eq_ok += 1}
    if make_str(0 0) =? nil_s {eq_ok += 1}
    if nil_s not=? make_str(1 1) {ne_ok += 1}
    if make_str(1 1) not=? nil_s {ne_ok += 1}
    if nil_s <? make_str(1 1) {cmp_sum += 1}
    if make_str(1 1) >? nil_s {cmp_sum += 1}
    loop n in lens {
        let a=make_str(n 7)
        let b=make_str(n 7)
        if a =? b {eq_ok += 1}
        if a =? a {eq_ok += 1}
        if not (a <? b) and not (a >? b) {cmp_sum += 1}
        if n >? 0 {
            let bs:array<uint8>=[]
            loop i in [0..n) {bs.push(uint8((i * 13 + 7) % 251))}
            let probes:array<int64>=[0 n // 2 n - 1]
            loop pos in probes {
                let saved=bs[pos]
                bs[pos]=uint8((int64(saved) + 1) % 251)
                let c=raw_str(bs)
                if a not=? c {ne_ok += 1}
                let lt=a <? c
                let gt=a >? c
                if (int64(saved) <? int64(bs[pos])) =? lt and (int64(saved) >? int64(bs[pos])) =? gt {cmp_sum += 1}
                bs[pos]=saved
            }
        }
    }
    let fsum:int64=0
    let long_s="abcdefgh0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_end!"
    fsum += find_byte(long_s b'a' (-5))
    fsum += find_byte(long_s b'!' 0)
    fsum += find_byte(long_s b'!' 48)
    fsum += find_byte(long_s b'!' 49)
    fsum += find_byte(long_s b'?' 0)
    fsum += find_byte("" b'a' 0)
    fsum += find_byte("xyz" b'z' 1)
    printl"{eq_ok}|{ne_ok}|{cmp_sum}|{fsum}"
}
'''
    _build_and_compare_default_vs_release(compiler, tmp_path, 'b68_str_rt', code, '46|65|87|95')


def test_direct_rt_alloc_grow_hash_and_max(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks

Triple:type=[a:int64 b:int64 c:int64]

main=():>void=>{
    # Exercise __arr_push_slot, __arr_grow_more, __grow_alloc, __arr_bytes, __alloc_size
    # across element sizes 1, 4, 8, and 24 bytes.
    let b1:array<uint8>=[]
    let b4:array<int32>=[]
    let b8:array<int64>=[]
    let b24:array<Triple>=[]
    loop i in [0..300) {
        b1.push(uint8(i % 251))
        b4.push(int32(i * 3 - 50))
        b8.push(i * 11)
        b24.push(Triple(i i * 2 i * 3))
    }
    # Exercise __alloc_z freelist + __alloc_slow + __free across small and large (>256KB) blocks.
    let big_sum:int64=0
    loop round in [0..3) {
        let big=fill(int64(round + 1) 40000)
        big_sum += big[0] + big[39999]
    }
    # Exercise __hk_bytes (all length buckets 0..48) and __hk_mum via dict<string, int64>.
    let d:dict<string int64>=[]
    let ksum:int64=0
    loop n in [0..45) {
        let bs:array<uint8>=[]
        loop j in [0..n) {bs.push(uint8(65 + (j + n) % 26))}
        let k=(bs as string | none) ?? ""
        d[k]=n * 7 + 1
    }
    loop n in [0..45) {
        let bs:array<uint8>=[]
        loop j in [0..n) {bs.push(uint8(65 + (j + n) % 26))}
        let k=(bs as string | none) ?? ""
        ksum += d.get(k) ?? -1
    }
    # Exercise signed/unsigned/narrow max overloads.
    let m0=max(int64(-10) int64(-3)) + max(int64(42) int64(17))
    let m1=int64(max(uint64(5) uint64(99))) + int64(max(int32(-5) int32(4))) + int64(max(uint8(200) uint8(12)))
    let chk=int64(b1[299]) + int64(b4[299]) + b8[299] + b24[299].c
    printl"{chk}|{big_sum}|{ksum}|{m0}|{m1}"
}
'''
    _build_and_compare_default_vs_release(compiler, tmp_path, 'b68_alloc_hash_max', code, '5081|12|6975|39|303')


def test_facts_loop_widening_match_and_comprehensions(compiler, tmp_path):  # noqa: F811
    code = '''
sum_widened=(xs:array<int>):>int=>{
    let total:int=0
    let i:int64=0
    loop i <? xs.length {
        total += xs[i]
        i += 1
    }
    total
}

match_wild=(x:int):>int=>{
    match x {
        <0> => 10
        <1> => 20
        _ => x * 3
    }
}

make_fixed=(seed:int):>array<int length=4>=>{
    [loop i in [0..4) seed + i]
}

make_str_owned=(x:int64):>string=>{
    if x >? 0 {"pos_{x}"} else {"nonpos"}
}

main=():>void=>{
    let xs:array<int>=[3 5 7 11]
    let f=make_fixed(10)
    let fsum=f[0] + f[1] + f[2] + f[3]
    let m=match_wild(0) + match_wild(1) + match_wild(4)
    printl"{sum_widened(xs)}|{fsum}|{m}|{make_str_owned(5)}|{make_str_owned(0)}"
}
'''
    _build_and_compare_default_vs_release(compiler, tmp_path, 'b68_facts_bl', code, '26|46|42|pos_5|nonpos')
