"""Release codegen and optimizer tests: shrink-wrapping, btq, slot-copy elision, RC, arr_len CSE."""
import re
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler_bin, tmp_path, name, source, release=False):
    src = tmp_path / f'{name}.dewy'
    exe = tmp_path / f'{name}_{"rel" if release else "dbg"}'
    src.write_text(source)
    cmd = [compiler_bin, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return exe, ran.stdout


def test_release_codegen_opts_parity_and_patterns(compiler, tmp_path):  # noqa: F811
    source = r'''
$runtime_checks

U64:type=uint64<overflow='wrap'>
Big:type=[a:int64=0 b:int64=0 c:int64=0 d:int64=0]

bit_check=(mask:U64 bit:int64):>int64=>{
    if bit <? -1000 {return bit_check(mask bit + 1)}
    let b=U64(bit & 63)
    if (mask & (U64(1) << b)) not=? U64(0) {return 1}
    0
}

make_big=(flag:int64 x:int64):>Big=>{
    if flag <? -1000 {return make_big(flag + 1 x)}
    if flag =? 0 {return Big(0 0 0 x)}
    let acc:int64=0
    loop i in [0..flag) {
        acc += x + i * 3
    }
    Big(acc x flag acc + x)
}

len_and_clear=(@xs:array<int64> off:int64):>int64=>{
    if off <? -1000 {return len_and_clear(@xs off + 1)}
    let n1=xs.length
    let diff:int64=0
    if xs.length - off >? 0 {
        diff=xs.length - off
    }
    if xs.length >? 0 {
        xs.clear()
    }
    let n2=xs.length
    n1 * 100 + diff * 10 + n2
}

many_args_pressure=(a0:int64 a1:int64 a2:int64 a3:int64 a4:int64 a5:int64 a6:int64 a7:int64):>int64=>{
    if a0 <? -1000 {return many_args_pressure(a0 + 1 a1 a2 a3 a4 a5 a6 a7)}
    let s0=a0 + a6
    let s1=a1 + a7
    let s2=a2 * 3 + a6
    let s3=a3 * 5 + a7
    let s4=a4 + s0 + s1
    let s5=a5 + s2 + s3
    let total:int64=0
    loop i in [0..4) {
        let t0=s0 + i * a6
        let t1=s1 + i * a7
        let t2=s2 + t0
        let t3=s3 + t1
        total += t0 + t1 + t2 + t3 + s4 + s5
    }
    total + a6 * a7
}

rc_ops=(@a:array<int64> @b:array<int64> take_b:bool):>int64=>{
    if a.length >? 0 and b.length >? 0 {
        let keep=if take_b {b} else {a}
        let s=keep.length
        if take_b {a.clear()} else {b.clear()}
        return s + a.length + b.length
    }
    0
}

main=():>void=>{
    let m:U64=U64(0x8000000100000015)
    printl("bt={bit_check(m 0)},{bit_check(m 1)},{bit_check(m 2)},{bit_check(m 32)},{bit_check(m 63)},{bit_check(m 64)},{bit_check(m -1)}")
    let b0=make_big(0 42)
    let b1=make_big(5 7)
    printl("big0={b0.a},{b0.b},{b0.c},{b0.d}")
    printl("big1={b1.a},{b1.b},{b1.c},{b1.d}")
    let xs:array<int64>=[10 20 30 40]
    let emp:array<int64>=[]
    printl("lc={len_and_clear(@xs 1)},{len_and_clear(@emp 1)}")
    printl("ma={many_args_pressure(1 2 3 4 5 6 7 8)}")
    let x1:array<int64>=[1 2 3]
    let x2:array<int64>=[4 5]
    printl("rc={rc_ops(@x1 @x2 true)},{x1.length},{x2.length}")
}
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'rel_opts', source, release=False)
    rel_exe, rel_out = _build_and_run(compiler, tmp_path, 'rel_opts', source, release=True)
    assert rel_out == dbg_out
    assert 'bt=1,0,1,1,1,1,1' in rel_out
    assert 'big0=0,0,0,42' in rel_out
    assert 'big1=65,7,5,72' in rel_out
    assert 'lc=430,0' in rel_out
    assert 'rc=4,0,2' in rel_out
    dis = subprocess.run(['objdump', '-d', str(rel_exe)], capture_output=True, text=True, timeout=patience(30))
    if dis.returncode == 0:
        m = re.search(r'<bit_check>:\n(.*?)(?:\n\n|\Z)', dis.stdout, re.S)
        assert m is not None
        assert '\tbt ' in m.group(1) or '\tbtq ' in m.group(1), f'expected bt in bit_check:\n{m.group(1)}'


def test_release_mt_rc_direct_register(compiler, tmp_path):  # noqa: F811
    source = r'''
$runtime_checks

worker=(xs:array<int64> tag:int64 out:Channel<int64>):>void | Unsent<int64>=>{
    let acc:int64=0
    loop i in [0..xs.length) {
        let copy=xs
        acc += copy[i] + tag
    }
    out.send(acc) or_throw
}

main=():>void=>{
    let a:array<int64>=[1 2 3 4 5]
    let b:array<int64>=[10 20 30]
    let ch=channel<int64>(4)
    let total:int64=0
    concurrent {
        spawn {
            concurrent {
                spawn worker(a 1 ch)
                spawn worker(b 2 ch)
            }
            ch.close()
        }
        loop true {
            let v=ch.receive
            if v is? Closed or v is? Canceled {break}
            total += v
        }
    }
    printl("{total},{a.length},{b.length}")
}
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'rel_mt_rc', source, release=False)
    _, rel_out = _build_and_run(compiler, tmp_path, 'rel_mt_rc', source, release=True)
    assert rel_out == dbg_out
    assert rel_out.strip() == '86,5,3'
