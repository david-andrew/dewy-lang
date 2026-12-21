"""Focused regression tests for Batch 76 runtime optimizations:
- Hardware floor/ceil/trunc IR lowering (ffloor/fceil/ftrunc) preserving IEEE-754 edge cases
- Checked int64(f) via raw cvttsd2si + cold INT64_MIN sentinel guard and x64 cmp $1 peephole
- 40-64B float-heavy record SRA (up to 8 lanes with <= 4 non-float lanes) and copy-partner
  soundness when >4 non-float lanes are rejected
- exact_count_bounds for constant floor-division (including int64.min), math_int fixed-int
  helpers, IN_fixed_abs, unmutated (vs mutated) array-literal indexing, and const-ident
  power-of-two/general // and % lowering
- lib/std/heap.jo Floyd hole-sifting with __permutable_data across value, managed, nested,
  and shared (COW) heaps
"""
import os
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_compare(compiler, tmp_path, name, code, expected_stdout, check_determinism=False):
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

    if check_determinism:
        rel_1w = tmp_path / f'{name}_rel_1w'
        rel_4w = tmp_path / f'{name}_rel_4w'
        for binary, workers in [(rel_1w, '1'), (rel_4w, '4')]:
            env = {**os.environ, 'DEWY_EMIT_WORKERS': workers}
            built = subprocess.run(
                [compiler, 'build', src, '-o', binary, '--release'],
                capture_output=True, text=True, timeout=patience(60), env=env,
            )
            assert built.returncode == 0, built.stdout + built.stderr
        assert rel_1w.read_bytes() == rel_4w.read_bytes(), f'{name}: 1w != 4w release output'


def _expect_trap(compiler, tmp_path, name, code):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    for tag, flags in [('def', []), ('rel', ['--release'])]:
        binary = tmp_path / f'{name}_{tag}'
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
        res = subprocess.run([binary], capture_output=True, text=True, timeout=patience(15))
        assert res.returncode != 0, f'{name} ({tag}) expected trap, got rc=0 stdout={res.stdout!r}'


def test_hardware_floor_ceil_trunc_edge_cases(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks
sign_neg_zero = (x:float64):>int64 => if x =? 0.0 and (1.0 / x) <? 0.0 { 1 } else { 0 }

main = ():>void => {
    let vals:array<float64> = [-0.0 0.0 -0.5 0.5 -1.5 1.5 -2.0 2.0 4503599627370495.5 -4503599627370495.5 9007199254740992.0 -9007199254740992.0]
    let exp_f:array<float64> = [-0.0 0.0 -1.0 0.0 -2.0 1.0 -2.0 2.0 4503599627370495.0 -4503599627370496.0 9007199254740992.0 -9007199254740992.0]
    let exp_c:array<float64> = [-0.0 0.0 -0.0 1.0 -1.0 2.0 -2.0 2.0 4503599627370496.0 -4503599627370495.0 9007199254740992.0 -9007199254740992.0]
    let exp_t:array<float64> = [-0.0 0.0 -0.0 0.0 -1.0 1.0 -2.0 2.0 4503599627370495.0 -4503599627370495.0 9007199254740992.0 -9007199254740992.0]
    let ok_f:int64 = 1
    let ok_c:int64 = 1
    let ok_t:int64 = 1
    loop i in [0..vals.length) {
        if floor(vals[i]) not=? exp_f[i] { ok_f = 0 }
        if ceil(vals[i]) not=? exp_c[i] { ok_c = 0 }
        if trunc(vals[i]) not=? exp_t[i] { ok_t = 0 }
    }
    let nz_f = sign_neg_zero(floor(-0.0))
    let nz_c = sign_neg_zero(ceil(-0.5))
    let nz_t = sign_neg_zero(trunc(-0.5))
    let pz_f = sign_neg_zero(floor(0.5))
    let z:float64 = 0.0
    let inf:float64 = 1.0 / z
    let ninf:float64 = -1.0 / z
    let nan:float64 = z / z
    let inf_ok = if floor(inf) =? inf and ceil(inf) =? inf and trunc(inf) =? inf and floor(ninf) =? ninf and ceil(ninf) =? ninf and trunc(ninf) =? ninf { 1 } else { 0 }
    let nan_ok = if floor(nan) not=? floor(nan) and ceil(nan) not=? ceil(nan) and trunc(nan) not=? trunc(nan) { 1 } else { 0 }
    print("{ok_f}{ok_c}{ok_t} {nz_f}{nz_c}{nz_t}{pz_f} {inf_ok} {nan_ok}")
}
'''
    _build_and_compare(compiler, tmp_path, 'hw_floor_ceil_trunc', code, '111 1110 1 1')


def test_checked_float_to_int64_and_int64_min_peephole(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks
check_eq_min = (x:int64):>int64 => {
    let mn:int64 = -9223372036854775807 - 1
    let a:int64 = if x =? mn { 1 } else { 0 }
    let b:int64 = if x not=? mn { 2 } else { 0 }
    a + b
}

to_i64 = (x:float64):>int64 => int64(x)
to_i64_f32 = (x:float32):>int64 => int64(x)
to_u64 = (x:float64):>uint64 => uint64(x)

main = ():>void => {
    let mn:int64 = -9223372036854775807 - 1
    let from_exact_min = to_i64(-9223372036854775808.0)
    let from_f32_min = to_i64_f32(float32(-9223372036854775808.0))
    let from_max_exact = to_i64(9223372036854774784.0)
    let from_floor = to_i64(floor(-3.25))
    let u0 = to_u64(0.0)
    let uhi = to_u64(9223372036854775808.0)
    let c0 = check_eq_min(mn)
    let c1 = check_eq_min(mn + 1)
    let c2 = check_eq_min(0)
    let c3 = check_eq_min(9223372036854775807)
    let ok_min = if from_exact_min =? mn and from_f32_min =? mn { 1 } else { 0 }
    let ok_max = if from_max_exact =? 9223372036854774784 { 1 } else { 0 }
    let ok_u = if u0 =? uint64(0) and uhi =? uint64(9223372036854775808) { 1 } else { 0 }
    print("{ok_min} {ok_max} {from_floor} {ok_u} {c0}{c1}{c2}{c3}")
}
'''
    _build_and_compare(compiler, tmp_path, 'float_to_i64_ok', code, '1 1 -4 1 1222', check_determinism=True)

    # Every out-of-range / NaN / Inf float-to-int64 and float-to-uint64 must still trap.
    trap_cases = [
        ('i64_pos_2p63', 'let x:float64 = 9223372036854775808.0\nprint("{int64(x)}")'),
        ('i64_below_min', 'let x:float64 = -9223372036854777856.0\nprint("{int64(x)}")'),
        ('i64_nan', 'let z:float64 = 0.0\n    let x:float64 = z / z\n    print("{int64(x)}")'),
        ('i64_inf', 'let z:float64 = 0.0\n    let x:float64 = 1.0 / z\n    print("{int64(x)}")'),
        ('i64_ninf', 'let z:float64 = 0.0\n    let x:float64 = -1.0 / z\n    print("{int64(x)}")'),
        ('i64_f32_pos_2p63', 'let x:float32 = float32(9223372036854775808.0)\nprint("{int64(x)}")'),
        ('u64_neg', 'let x:float64 = -1.0\nprint("{uint64(x)}")'),
        ('u64_2p64', 'let x:float64 = 18446744073709551616.0\nprint("{uint64(x)}")'),
    ]
    for name, body in trap_cases:
        _expect_trap(compiler, tmp_path, f'trap_{name}', f'$runtime_checks\nmain = ():>void => {{\n    {body}\n}}\n')


def test_float_heavy_64b_sra_and_int_heavy_copy(compiler, tmp_path):  # noqa: F811
    code = '''
$runtime_checks
Body5:type = [x:float64 y:float64 vx:float64 vy:float64 r:float64]
Part6:type = [x:float64 y:float64 vx:float64 vy:float64 life:float64 max_life:float64]
Mixed8:type = [a:float64 b:float64 c:float64 d:float64 e:float64 f:float64 tag:int64 id:int64]
Ints6:type = [a:int64 b:int64 c:int64 d:int64 e:int64 f:int64]

step_all = (n:int64):>[int64 int64 int64 int64] => {
    let bs:array<Body5> = []
    let ps:array<Part6> = []
    let ms:array<Mixed8> = []
    let is6:array<Ints6> = []
    loop i in [0..n) {
        let fi = float64(i)
        bs.push(Body5[fi fi * 0.5 1.0 -0.5 2.0])
        ps.push(Part6[fi -fi 0.25 0.75 float64((i % 5) + 1) 5.0])
        ms.push(Mixed8[fi 1.0 2.0 3.0 4.0 5.0 i i * 3])
        is6.push(Ints6[i i + 1 i + 2 i + 3 i + 4 i + 5])
    }
    loop step in [0..4) {
        loop i in [0..bs.length) {
            let b = bs[i]
            b.x = b.x + b.vx
            b.y = b.y + b.vy
            if b.x >? 10.0 { b.vx = -b.vx }
            bs[i] = b
        }
        let i:int64 = 0
        loop i <? ps.length {
            let p = ps[i]
            p.life = p.life - 1.0
            if p.life <=? 0.0 {
                let last = ps.length - 1
                ps[i] = ps[last]
                ps.pop();
            } else {
                p.x = p.x + p.vx
                p.y = p.y + p.vy
                ps[i] = p
                i += 1
            }
        }
        loop j in [0..ms.length) {
            let m = ms[j]
            m.a = m.a + m.b + m.c
            m.tag = m.tag + 1
            ms[j] = m
        }
        loop j in [0..is6.length) {
            let q = is6[j]
            let q2 = q
            q2.a = q2.a + q2.f
            q2.b = q2.b + 1
            is6[j] = q2
        }
    }
    let sb:float64 = 0.0
    loop b in bs { sb = sb + b.x + b.y }
    let sp:float64 = 0.0
    loop p in ps { sp = sp + p.x + p.y + p.life }
    let sm:int64 = 0
    loop m in ms { sm += int64(m.a) + m.tag }
    let si:int64 = 0
    loop q in is6 { si += q.a + q.b + q.c + q.d + q.e + q.f }
    [int64(sb * 4.0) int64(sp * 4.0) sm si]
}

main = ():>void => {
    let [r0 r1 r2 r3] = step_all(12)
    print("{r0} {r1} {r2} {r3}")
}
'''
    _build_and_compare(compiler, tmp_path, 'sra_64b_float_and_int', code, '428 40 324 1128', check_determinism=True)


def test_exact_count_bounds_div_abs_array_lit_and_const_pow2(compiler, tmp_path):  # noqa: F811
    code = '''
const W = 32
const P1 = 1
const P5 = 5
const DX:array<int64> = [1 -1 0 0]

heuristic_i64 = (a:int64 b:int64):>int64 => {
    $runtime_checks
    abs((a % int64(W)) - (b % int64(W))) + abs((a // int64(W)) - (b // int64(W)))
}

heuristic_int = (a:int b:int):>int => {
    abs((a % W) - (b % W)) + abs((a // W) - (b // W))
}

mutated_array_no_overflow = ():>int => {
    let xs:array<int64> = [1 -1 0 0]
    xs[0] = 9223372036854775807
    # Mutated array literal must NOT be treated as bounded by [1, -1, 0, 0]!
    let big:int = xs[0] + 10
    big - 9223372036854775807
}

main = ():>void => {
    let mn:int64 = -9223372036854775807 - 1
    let mx:int64 = 9223372036854775807
    let q_min = mn // int64(W)
    let q_neg1 = int64(-1) // int64(W)
    let q_max = mx // int64(W)
    let h1 = heuristic_i64(33 1023)
    let h2 = heuristic_int(33 1023)
    let h_neg = heuristic_int(-1 32)
    let huge:int = 1000000000000000000000000000000 + 19
    let huge_mod = huge % W
    let div1 = int(-7) // P1
    let mod1 = int(-7) % P1
    let div5 = int(-7) // P5
    let mod5 = int(-7) % P5
    let unmut_sum:int64 = 0
    let dy:array<int64> = [0 0 1 -1]
    loop i in [0..4) { unmut_sum += DX[i] + dy[i] }
    let mut_ok = mutated_array_no_overflow()
    let q_ok = if q_min =? -288230376151711744 and q_neg1 =? -1 and q_max =? 288230376151711743 { 1 } else { 0 }
    print("{q_ok} {h1} {h2} {h_neg} {huge_mod} {div1} {mod1} {div5} {mod5} {unmut_sum} {mut_ok}")
}
'''
    # heuristic(33, 1023): (1,1) vs (31,31) -> 30 + 30 = 60
    # heuristic(-1, 32): (31,-1) vs (0,1) -> 31 + 2 = 33
    # 10^30 % 32 == 0, so (10^30 + 19) % 32 == 19
    # -7 // 1 = -7, -7 % 1 = 0, -7 // 5 = -2, -7 % 5 = 3
    _build_and_compare(compiler, tmp_path, 'ecb_div_const_pow2', code, '1 60 60 33 19 -7 0 -2 3 0 10')


def test_heap_hole_sift_managed_and_cow(compiler, tmp_path):  # noqa: F811
    code = '''
Pair:type = [id:int64 tag:string]

main = ():>void => {
    # 1. Single-element heap
    let h1:Heap<int64> = []
    h1.push(99 1.5)
    let one = h1.pop

    # 2. Managed Heap<string> with COW isolation
    let hs:Heap<string> = []
    hs.push("c" 3.0)
    hs.push("a" 1.0)
    hs.push("d" 4.0)
    hs.push("b" 2.0)
    let hs_copy = hs
    hs.push("z" 0.5)
    let z0 = hs.pop
    let a0 = hs.pop
    let orig_a = hs_copy.pop
    let orig_b = hs_copy.pop
    let orig_c = hs_copy.pop
    let orig_d = hs_copy.pop

    # 3. Managed struct Heap<Pair> with ordering + duplicates + descending pushes
    let hp:Heap<Pair> = []
    loop i in [0..20) {
        let p = float64(20 - (i % 7))
        hp.push(Pair[i "item-{i}"] p)
    }
    let last_p:float64 = -1.0
    let ordered:int64 = 1
    let sum_id = 0
    loop hp.length >? 0 {
        let pri = hp.peek_priority
        if pri <? last_p { ordered = 0 }
        last_p = pri
        let item = hp.pop
        sum_id += item.id
    }

    # 4. Nested managed Heap<array<int64>> (growable RC-managed arrays)
    let ha:Heap<array<int64>> = []
    ha.push([3 30] 3.0)
    ha.push([1 10] 1.0)
    ha.push([2 20] 2.0)
    let a1 = ha.pop
    let a2 = ha.pop
    let a3 = ha.pop
    let asum = (if a1.length >? 1 { a1[1] } else { 0 }) * 100 + (if a2.length >? 1 { a2[1] } else { 0 }) * 10 + (if a3.length >? 1 { a3[1] } else { 0 })

    # 5. NaN priority terminates cleanly
    let hn:Heap<int64> = []
    let z:float64 = 0.0
    let nan:float64 = z / z
    hn.push(1 2.0)
    hn.push(2 nan)
    hn.push(3 1.0)
    let nsum = hn.pop + hn.pop + hn.pop

    print("{one} {z0}{a0} {orig_a}{orig_b}{orig_c}{orig_d} {ordered} {sum_id} {asum} {nsum}")
}
'''
    _build_and_compare(compiler, tmp_path, 'heap_hole_sift_managed', code, '99 za abcd 1 190 1230 6')

    _expect_trap(
        compiler, tmp_path, 'heap_empty_pop',
        '$runtime_checks\nmain = ():>void => {\n    let h:Heap<int64> = []\n    print("{h.pop}")\n}\n',
    )
