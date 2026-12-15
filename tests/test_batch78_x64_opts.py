"""Focused regression tests for Batch 78 x64 backend optimizations:
- Release cold-tail splitting (x_cold_ifs, x_cold_blks, x_int_fail) with
  accurate panic backtraces (function names + line numbers), cold-block loop
  resume, and DEWY_EMIT_WORKERS=1 == 4 determinism.
- Widened x64 shrink-wrapping: stack-param functions (<= 16 params), straight-line
  block prefixes before branching, re-definitions of remapped locals (e.g.,
  array length guards), and remapping caller-saved collisions with parameter
  registers or active remaps.
- Widened RAX temporaries: base-address load/store in RAX and shared consumer
  checks across call-branch and general-branch RAX temps.
- Two-address forward coalescing and 2-hop call-argument / forward coalescing.
- Leaf-loop-only loop alignment and JCC erratum padding (preserving nested
  leaf loops inside call-containing outer loops).
"""
import hashlib
import os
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


def test_release_cold_tail_panics_backtraces_and_determinism(compiler, tmp_path):  # noqa: F811
    code = '''$runtime_checks

boom_bounds = (xs:array<int64> idx:int64):>int64 => {
    if idx <? -999999 { return boom_bounds(xs 0) }
    xs[idx]
}

boom_overflow = (a:int64 b:int64):>int64 => {
    if a <? -999999 and b <? -999999 { return boom_overflow(0 0) }
    a + b
}

grow_in_loop = (n:int64):>int64 => {
    let acc:array<int64> = []
    let sum:int64 = 0
    loop i in [0..n) {
        acc.push(i * 3 + 1)
        if acc.length >? 4 {
            sum += acc[acc.length - 1] - acc[0]
        }
    }
    sum + acc.length
}

main = (args:array<string>):>void => {
    if args.length >? 1 and args[1] =? "bounds" {
        let xs:array<int64> = [10 20 30]
        printl("{boom_bounds(xs 5)}")
        return
    }
    if args.length >? 1 and args[1] =? "overflow" {
        let big:int64 = 9223372036854775807
        let one:int64 = if args.length >? 1 { 1 } else { 0 }
        printl("{boom_overflow(big one)}")
        return
    }
    printl("{grow_in_loop(64)}")
}
'''
    src = tmp_path / 'cold_tails.dewy'
    src.write_text(code)
    rel_w1 = tmp_path / 'cold_tails_w1'
    rel_w4 = tmp_path / 'cold_tails_w4'
    for binary, workers in [(rel_w1, '1'), (rel_w4, '4')]:
        env = os.environ.copy()
        env['DEWY_EMIT_WORKERS'] = workers
        built = subprocess.run(
            [compiler, 'build', '--release', src, '-o', binary],
            capture_output=True, text=True, env=env, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    assert hashlib.sha256(rel_w1.read_bytes()).digest() == hashlib.sha256(rel_w4.read_bytes()).digest()

    ok = subprocess.run([rel_w1], capture_output=True, text=True, timeout=patience(15))
    assert ok.returncode == 0, ok.stderr
    assert ok.stdout.strip() == '6094'

    # x_cold_ifs bounds panic backtrace must resolve exact function name & line
    b_res = subprocess.run([rel_w1, 'bounds'], capture_output=True, text=True, timeout=patience(15))
    assert b_res.returncode != 0
    b_err = b_res.stdout + b_res.stderr
    assert 'boom_bounds' in b_err, b_err
    assert ':5' in b_err, b_err

    # x_int_fail overflow panic backtrace must resolve exact function name & caller frame
    o_res = subprocess.run([rel_w1, 'overflow'], capture_output=True, text=True, timeout=patience(15))
    assert o_res.returncode != 0
    o_err = o_res.stdout + o_res.stderr
    assert 'boom_overflow' in o_err, o_err
    assert 'called from main (cold_tails.dewy:34)' in o_err, o_err


def test_shrink_wrap_stack_params_and_remapped_guards(compiler, tmp_path):  # noqa: F811
    code = '''$runtime_checks
Word:type=int64<overflow='wrap'>

Box:type=[
    xs:array<Word>=[]
    tag:Word=0
]

sink_work = (x:Word y:Word):>Word => {
    if x <? -999999 { return sink_work(0 0) }
    x * 7 + y * 3 + 11
}

# 8 int params (2 on stack) with fast early exit before touching stack params
sw_stack_ints = (a:Word b:Word c:Word d:Word e:Word f:Word g:Word h:Word):>Word => {
    if a =? 0 and b =? 0 { return 0 }
    let t1 = sink_work(a + c  b + d)
    let t2 = sink_work(e + g  f + h)
    t1 + t2 + g * 13 + h * 17
}

# 10 float params (2 on stack) + int guard
sw_stack_floats = (flag:Word f0:float64 f1:float64 f2:float64 f3:float64 f4:float64 f5:float64 f6:float64 f7:float64 f8:float64 f9:float64):>int64 => {
    if flag =? 0 { return 0 }
    let w = sink_work(flag  3)
    int64(f0 + f1 + f2 + f3 + f4 + f5 + f6 + f7 + f8 * 2.0 + f9 * 3.0) + int64(w)
}

# Array length guard (re-def of remapped local + param_int_mask collision live across split)
sw_arr_len_guard = (bx:Box idx:Word scale:Word bonus:Word):>Word => {
    if bx.xs.length =? 0 { return 0 }
    let n = Word(bx.xs.length)
    let first = bx.xs[0]
    let last = bx.xs[n - 1]
    let s1 = sink_work(first + idx  scale + bonus)
    let s2 = sink_work(last + n  bx.tag + bonus)
    s1 + s2 + idx * scale + bonus + n
}

# Straight-line globals + early return with multiple remaps
let g_arr:array<Word> = [5 10 15 20 25]
let g_pos:Word = 0

sw_global_step = ():>Word => {
    let p = g_pos
    let k = g_arr[p]
    if k =? 5 {
        g_pos = p + 1
        return 0
    }
    let s = sink_work(k  p)
    g_pos = p + 1
    s + k + p
}

main = ():>void => {
    let r0 = sw_stack_ints(0 0 1 2 3 4 5 6)
    let r1 = sw_stack_ints(1 2 3 4 5 6 7 8)
    let f0 = sw_stack_floats(0 1.0 2.0 3.0 4.0 5.0 6.0 7.0 8.0 9.0 10.0)
    let f1 = sw_stack_floats(2 1.0 2.0 3.0 4.0 5.0 6.0 7.0 8.0 9.0 10.0)
    let empty = Box()
    let full = Box(xs=[3 6 9 12] tag=4)
    let a0 = sw_arr_len_guard(empty 2 5 7)
    let a1 = sw_arr_len_guard(full 2 5 7)
    let g0 = sw_global_step()
    let g1 = sw_global_step()
    printl("{r0} {r1} {f0} {f1} {a0} {a1} {g0} {g1} {g_pos}")
}
'''
    _build_and_compare(
        compiler, tmp_path, 'sw_stack_remap', code,
        '0 421 0 118 0 259 0 95 2',
    )


def test_rax_base_mem_call_branch_and_2hop_coalescing(compiler, tmp_path):  # noqa: F811
    code = '''
Word:type=int64<overflow='wrap'>

Pair:type=[
    x:Word=0
    y:Word=0
]

get_pair = (arr:array<Pair> i:Word):>ptr<Pair> => $unsafe {
    if i <? -999999 { return get_pair(arr 0) }
    arr.ptr + i
}

get_val = (x:Word):>Word => {
    if x <? -999999 { return get_val(0) }
    x * 5 - 3
}

sink3 = (a:Word b:Word c:Word):>Word => {
    if a <? -999999 { return sink3(0 0 0) }
    a * 11 + b * 7 + c * 3
}

# Exercise call->base load, call->base store, call->branch->alu/store/load,
# 2-hop call_pref (sub -> sar -> call), and nested call/leaf loops.
run_all = (arr:array<Pair> n:Word):>Word => $unsafe {
    let acc:Word = 0
    let out:array<Word> = [0 0 0 0 0 0 0 0]
    loop i in [0..n) {
        # call -> base store (RAX base) and call -> base load (RAX base)
        let p0 = get_pair(arr i)
        p0[0].x = i * 32 + 17
        let p1 = get_pair(arr i)
        let lx = p1[0].x

        # call -> branch -> ALU / store (ra_rax_call_branch_ok)
        let v = get_val(i)
        if v >? 0 {
            out[i & 7] = v
            acc += (v xor 3)
        }

        # 2-hop call_pref: sub -> sar -> call arg0
        let diff = lx - 17
        let shifted = diff >> 5
        let s = sink3(shifted  (i xor 1)  acc & 15)
        acc += s

        # Inner leaf loop nested inside call-containing outer loop
        let inner:Word = 0
        let j:Word = 0
        loop j <? (i + 3) {
            if (j & 1) =? 0 { inner += j * 3 }
            else { inner += j }
            j += 1
        }
        acc += inner
    }
    let sum_out:Word = 0
    loop k in [0..8) { sum_out += out[k] }
    acc + sum_out
}

main = ():>void => {
    let arr:array<Pair> = []
    loop i in [0..12) { arr.push(Pair()) }
    printl("{run_all(arr 12)}")
}
'''
    _build_and_compare(
        compiler, tmp_path, 'rax_2hop_loops', code,
        '2074',
    )


def test_release_brtable_into_split_cold_block(compiler, tmp_path):
    """brtable jump-table entries targeting deferred cold blocks must patch across the hot/cold split."""
    code = '''
$runtime_checks
BoxA:type = [xs:array<int64>]
BoxB:type = [s:string]
BoxC:type = [x:int64]
BoxD:type = [y:int64]
Kind:type = BoxA | BoxB | BoxC | BoxD

make_kind = (i:int64):>Kind => {
    let r = i % 4
    if r =? 0 { return BoxA[[i i + 1]] }
    if r =? 1 { return BoxB["hi"] }
    if r =? 2 { return BoxC[i * 3] }
    BoxD[i * 5 + 1]
}

dispatch_all = (n:int64):>int64 => {
    let acc:int64 = 0
    let log:array<int64> = []
    loop i in [0..n) {
        let v = make_kind(i)
        match v {
            a:BoxA => {
                acc += a.xs.length
                log.push(a.xs.length)
            }
            b:BoxB => {
                acc += b.s.length
                log.push(b.s.length)
            }
            c:BoxC => {
                acc += c.x
                log.push(c.x)
            }
            d:BoxD => {
                acc += d.y
                log.push(d.y)
            }
        }
    }
    let sum:int64 = 0
    loop x in log { sum += x }
    acc + sum
}

main = ():>void => {
    printl("{dispatch_all(20)}")
}
'''
    _build_and_compare(
        compiler, tmp_path, 'brtable_cold_split', code,
        '900',
    )
