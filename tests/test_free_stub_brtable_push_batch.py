"""Regression tests for inline __free stub fast path, unchecked enum/u8 brtable, and batched scalar array.push."""
import subprocess

import pytest

from tests.support import compiler
from tests.waiting import patience


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_free_stub_fast_and_slow_paths(compiler, tmp_path, flags):
    src = tmp_path / 'free_stub.dewy'
    src.write_text('''
$runtime_checks

touch_xmm = (seed:float64 n:int64):>float64 => {
    let a:float64 = seed + 1.25
    let b:float64 = seed * 2.5
    let c:float64 = seed - 0.75
    let d:float64 = seed * 0.5 + 3.0
    let acc:float64 = 0.0
    loop i in [0..n) {
        let tmp:array<int64> = [i i + 1 i + 2 i + 3]
        acc += float64(tmp.length) * 0.25
    }
    a + b + c + d + acc
}

large_alloc_free = (n:int64):>int64 => {
    let total:int64 = 0
    loop k in [0..n) {
        let big:array<uint8> = fill(uint8(k & 255) 300000)
        total += int64(big[0]) + int64(big[299999])
    }
    total
}

main = ():>void => {
    let f = touch_xmm(4.0 200)
    let g = large_alloc_free(4)
    printl("{int64(f)} {g}")
}
''', encoding='utf-8')
    out = tmp_path / 'free_stub'
    built = subprocess.run([compiler, 'build', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr
    # a=5.25, b=10.0, c=3.25, d=5.0 -> 23.5 + 200*1.0 = 223.5 -> 223
    # g = 2*(0+1+2+3) = 12
    assert run.stdout.strip() == '223 12'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_unchecked_enum_and_u8_brtable(compiler, tmp_path, flags):
    src = tmp_path / 'brtable_enum.dewy'
    src.write_text('''
$runtime_checks

Op:type = 'a' | 'b' | 'c' | 'd' | 'e' | 'f' | 'g' | 'h'
Val:type = int64 | string | bool | float64

eval_op = (op:Op):>int64 => match op {
    <'a'> => 10
    <'b'> => 20
    <'c'> => 30
    <'d'> => 40
    <'e'> => 50
    <'f'> => 60
    <'g'> => 70
    <'h'> => 80
}

eval_wild = (op:Op):>int64 => match op {
    <'a'> => 1
    <'c'> => 3
    <'e'> => 5
    <'g'> => 7
    _ => 99
}

eval_val = (v:Val):>int64 => match v {
    x:int64 => x + 1
    s:string => s.length
    b:bool => if b {100} else {200}
    f:float64 => int64(f)
}

eval_u8 = (b:uint8):>int64 => match b {
    <0..63> => 1
    <64..127> => 2
    <128..191> => 3
    <192..255> => 4
}

main = ():>void => {
    let ops:array<Op> = ['a' 'b' 'c' 'd' 'e' 'f' 'g' 'h']
    let s1:int64 = 0
    let s2:int64 = 0
    loop o in ops {
        s1 += eval_op(o)
        s2 += eval_wild(o)
    }
    let s3:int64 = eval_val(10) + eval_val("abcd") + eval_val(true) + eval_val(7.0)
    let s4:int64 = 0
    loop i in [0..256) { s4 += eval_u8(uint8(i)) }
    printl("{s1} {s2} {s3} {s4}")
}
''', encoding='utf-8')
    out = tmp_path / 'brtable_enum'
    built = subprocess.run([compiler, 'build', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr
    # s1 = 360, s2 = 1+99+3+99+5+99+7+99 = 412, s3 = 11+4+100+7 = 122, s4 = 64*(1+2+3+4) = 640
    assert run.stdout.strip() == '360 412 122 640'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_batched_scalar_push_correctness(compiler, tmp_path, flags):
    src = tmp_path / 'push_batch.dewy'
    src.write_text('''
$runtime_checks

let g_log:array<int64> = []

pack_bytes = (n:int64):>array<uint8> => {
    let out:array<uint8> = []
    loop i in [0..n) {
        let base = uint8(i & 63)
        out.push(base)
        out.push(base + uint8(1))
        out.push(base + uint8(2))
        out.push(base + uint8(3))
    }
    out
}

cow_batch = ():>[int64 int64] => {
    let a:array<int64> = [10 20]
    let b = a
    a.push(30)
    a.push(40)
    a.push(50)
    [b.length a.length]
}

self_read_not_batched = ():>array<int64> => {
    let a:array<int64> = [1]
    a.push(a.length)
    a.push(a.length)
    a.push(a.length)
    a
}

push_global = (x:int64):>void => {
    g_log.push(x)
    g_log.push(0)
    g_log.push(x)
}

main = ():>void => {
    let bs = pack_bytes(50)
    let sum:int64 = 0
    loop b in bs { sum += int64(b) }
    let [bl al] = cow_batch()
    let sr = self_read_not_batched()
    push_global(7)
    push_global(9)
    printl("{bs.length} {sum} {bl} {al} {sr[0]},{sr[1]},{sr[2]},{sr[3]} {g_log.length} {g_log[0]},{g_log[1]},{g_log[2]},{g_log[3]},{g_log[4]},{g_log[5]}")
}
''', encoding='utf-8')
    out = tmp_path / 'push_batch'
    built = subprocess.run([compiler, 'build', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr
    # bs: 50 * 4 = 200 bytes; sum = sum_{i=0..49} (4*i + 6) = 4*(49*50/2) + 300 = 4900 + 300 = 5200
    assert run.stdout.strip() == '200 5200 2 5 1,1,2,3 6 7,0,7,9,0,9'
