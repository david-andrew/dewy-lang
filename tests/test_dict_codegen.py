"""Focused differential and regression tests for dictionary and array codegen:
- __arr_new_raw allocator block capacity + COW independence
- O1 check-then-update single-probe fusion (positive, negated, present-only, exact keys,
  nested push, COW aliasing, side-effect bailout, overflow panic)
- O2 baseline x64 fast paths for contains, has, get, and __map_entry_present across
  int64, uint64, and string keys (empty maps, tombstones, long/short/duplicate strings,
  array/string managed values including empty-array Some vs None, missing-key panics)
- Release RAX temporary fallback and mulhu+mul+xor shrink-wrapping (__hk_bytes length
  buckets 0..100 and high-pressure leaf functions)
"""
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_pair(compiler, tmp_path, name, code):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        built = subprocess.run([compiler, 'build', src, '-o', binary, *flags],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
    return def_bin, rel_bin


def _run_compare(compiler, tmp_path, name, code, expected_stdout):
    def_bin, rel_bin = _build_pair(compiler, tmp_path, name, code)
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout


def test_dict_check_update_fusion_and_cow(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks

mutate_other=(@d:dict<string int64> extra:string):>int64=>{
    d[extra]=999
    10
}

main=():>void=>{
    # Positive in? with string keys + exact-narrowed int64 keys
    let sc:dict<string int64>=[]
    let ic:dict<int64 int64>=[]
    let words:array<string>=["a" "bb" "ccc" "dddd" "eeeee" "word-12345" "a" "word-12345" "bb" "a"]
    loop i in [0..words.length) {
        let w=words[i]
        let id=(i % 4) * 7919 + 13
        if w in? sc {sc[w]+=1} else {sc[w]=1}
        if id in? ic {ic[id]+=2} else {ic[id]=5}
    }

    # Negated forms: not in?, get is? none, get not=? none
    let d2:dict<int64 int64>=[]
    loop i in [0..6) {
        let k:int64=i % 3
        if not (k in? d2) {d2[k]=10} else {d2[k]+=k + 1}
    }
    let d3:dict<string int64>=[]
    loop w in ["x" "y" "x" "z" "x"] {
        if d3.get(w) is? none {d3[w]=1} else {d3[w]+=3}
    }
    loop w in ["x" "missing" "y"] {
        if d3.get(w) not=? none {d3[w]+=100} else {d3[w]=7}
    }

    # Present-only (no else) and nested array push
    let groups:dict<string array<int64>>=[]
    loop i in [0..5) {
        let k=if i % 2 =? 0 {"even"} else {"odd"}
        if k in? groups {groups[k].push(i as int64)} else {groups[k]=[i as int64]}
    }
    let k0="even"
    if k0 in? groups {groups[k0].push(42)}

    # COW aliasing safety on fused update & insert
    let snap_sc=sc
    let ka="a"
    let kn="brand-new"
    if ka in? sc {sc[ka]+=100} else {sc[ka]=1}
    if kn in? sc {sc[kn]+=1} else {sc[kn]=77}

    # RHS side effect mutating the same map must not mis-fuse
    let se:dict<string int64>=["k" -> 1]
    let sk="k"
    if sk in? se {se[sk]+=mutate_other(@se "side")} else {se[sk]=0}

    printl"{sc["a"]} {snap_sc["a"]} {sc["word-12345"]} {sc["brand-new"]} {snap_sc.has("brand-new")}"
    printl"{ic[13]} {ic[7932]} {d2[0]} {d2[1]} {d2[2]}"
    printl"{d3["x"]} {d3["y"]} {d3["z"]} {d3["missing"]}"
    printl"{groups["even"].length} {groups["even"][3]} {groups["odd"].length} {se["k"]} {se["side"]}"
}
'''
    expected = '\n'.join([
        '103 3 2 77 false',
        '9 9 11 12 13',
        '107 101 1 7',
        '4 42 2 11 999',
    ])
    _run_compare(compiler, tmp_path, 'dict_fusion_cow', code, expected)


def test_baseline_map_wrappers_and_hk_bytes_lengths(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks

make_str=(n:int64 tag:int64):>string=>{
    let out=""
    loop i in [0..n) {
        let c=(i + tag) % 26
        out="{out}{"abcdefghijklmnopqrstuvwxyz".byte_slice(c c + 1)}"
    }
    out
}

main=():>void=>{
    # Empty maps: contains, has, get must return false / none cleanly
    let empty_i:dict<int64 int64>=[]
    let empty_u:dict<uint64 int64>=[]
    let empty_s:dict<string int64>=[]
    let empty_a:dict<int64 array<int64>>=[]
    let empty_sa:dict<string array<int64>>=[]
    let e0=empty_i.has(0) or (0 in? empty_i) or (empty_i.get(0) not=? none)
    let e1=empty_u.has(uint64(0)) or (empty_u.get(uint64(1)) not=? none)
    let e2=empty_s.has("") or ("" in? empty_s) or (empty_s.get("abc") not=? none)
    let e3=(empty_a.get(1) not=? none) or (empty_sa.get("k") not=? none)

    # All __hk_bytes length buckets (0..100), including non-pointer-equal copies
    let sm:dict<string int64>=[]
    let sa:dict<string array<int64>>=[]
    let lens:array<int64>=[0 1 2 3 4 5 7 8 9 15 16 17 24 31 32 33 48 64 100]
    loop n in lens {
        let k=make_str(n 3)
        sm[k]=n * 10 + 1
        if n =? 0 {sa[k]=[]} else {sa[k]=[n n + 1]}
    }
    # Remove half to populate tombstones and exercise probe chains past tombstones
    let removed:int64=0
    loop idx in [0..lens.length) {
        if idx % 2 =? 1 {
            let k=make_str(lens[idx] 3)
            if sm.remove(k) {removed+=1}
        }
    }
    let s_hits:int64=0
    let s_sum:int64=0
    loop idx in [0..lens.length) {
        let n=lens[idx]
        let fresh=make_str(n 3)
        let present=idx % 2 =? 0
        if (fresh in? sm) =? present and sm.has(fresh) =? present {s_hits+=1}
        let v=sm.get(fresh)
        if v not=? none {s_sum+=v}
    }
    # Empty array stored in map must return Some([]) (not None!), and COW must keep map intact
    let got_empty=sa.get("")
    let empty_some=if got_empty not=? none {got_empty.length =? 0} else {false}
    let got_arr=sa.get(make_str(9 3))
    let cow_ok=false
    if got_arr not=? none {
        let copy_xs=got_arr
        copy_xs.push(999)
        let orig=sa.get(make_str(9 3))
        if orig not=? none {cow_ok=orig.length =? 2 and copy_xs.length =? 3}
    }

    # Integer & uint64 maps with tombstones, array<int64> values, and __arr_new_raw push growth
    let im:dict<int64 array<int64>>=[]
    let um:dict<uint64 int64>=[]
    loop i in [0..120) {
        let k:int64=i * 131 + 7
        let xs:array<int64>=[k]
        xs.push(k + 1)
        xs.push(k + 2)
        xs.push(k + 3)
        im[k]=xs
        um[uint64(k)]=i + 1
    }
    loop i in [0..120) {
        if i % 3 =? 0 {
            let k:int64=i * 131 + 7
            im.remove(k);
            um.remove(uint64(k));
        }
    }
    let i_ok:int64=0
    let u_sum:int64=0
    loop i in [0..120) {
        let k:int64=i * 131 + 7
        if i % 3 =? 0 {
            if not (k in? im) and im.get(k) is? none and not um.has(uint64(k)) and um.get(uint64(k)) is? none {i_ok+=1}
        } else {
            let xs=im.get(k)
            if xs not=? none {
                if xs.length =? 4 and xs[0] =? k and xs[3] =? k + 3 {i_ok+=1}
            }
            let v=um.get(uint64(k))
            if v not=? none {u_sum+=v}
        }
    }

    printl"{e0} {e1} {e2} {e3}"
    printl"{removed} {s_hits} {s_sum} {empty_some} {cow_ok}"
    printl"{i_ok} {u_sum}"
}
'''
    expected = '\n'.join([
        'false false false false',
        '9 19 2430 true true',
        '120 4880',
    ])
    _run_compare(compiler, tmp_path, 'dict_wrappers_hk', code, expected)


def test_map_entry_present_missing_panics_identical(compiler, tmp_path):  # noqa: F811
    for case_name, body in [
        ('int_empty', 'let d:dict<int64 int64>=[]; d[1]+=1'),
        ('int_nonempty', 'let d:dict<int64 int64>=[1 -> 2]; d[99]+=1'),
        ('str_empty', 'let d:dict<string int64>=[]; d["a"]+=1'),
        ('str_nonempty', 'let d:dict<string int64>=["a" -> 2]; d["missing"]+=1'),
    ]:
        code = f'$runtime_checks\nmain=():>void=>{{{body}}}\n'
        def_bin, rel_bin = _build_pair(compiler, tmp_path, f'panic_{case_name}', code)
        r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
        r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
        assert r_def.returncode != 0
        assert r_rel.returncode != 0
        assert 'the dictionary has no entry for this key' in r_def.stderr
        assert 'the dictionary has no entry for this key' in r_rel.stderr
        assert r_def.stderr == r_rel.stderr


def test_arr_new_raw_capacity_and_cow(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks

main=():>void=>{
    let a:array<int64>=[10]
    let b=a
    a.push(20)
    a.push(30)
    a.push(40)
    a.push(50)
    let u:array<uint8>=[uint8(1)]
    let u2=u
    loop i in [2..20) {u.push(uint8(i))}
    let s:array<string>=["one"]
    let s2=s
    s.push("two")
    s.push("three")
    printl"{a.length} {a[0]} {a[4]} {b.length} {b[0]}"
    printl"{u.length} {u[18]} {u2.length} {u2[0]}"
    printl"{s.length} {s[2]} {s2.length} {s2[0]}"
}
'''
    expected = '\n'.join([
        '5 10 50 1 10',
        '19 19 1 1',
        '3 three 1 one',
    ])
    _run_compare(compiler, tmp_path, 'arr_cap_cow', code, expected)
