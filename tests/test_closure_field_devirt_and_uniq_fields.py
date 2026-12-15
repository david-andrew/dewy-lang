"""Regression tests for single-target closure-field devirtualization and loop-hoisted struct-field array uniqueness."""
import subprocess

import pytest

from tests.support import compiler
from tests.waiting import patience


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_closure_field_single_target_lambda_and_uniq_fields(compiler, tmp_path, flags):
    src = tmp_path / 'heap_devirt.dewy'
    src.write_text('''
BinaryHeap:type = <T>[
    items:array<T> = []
    less:((T T):>bool & no_effects)

    push = (value:T):>void => {
        items.push(value)
        let i:int64 = items.length - 1
        loop i >? 0 {
            let p:int64 = (i - 1) // 2
            if less(items[i] items[p]) {
                let tmp = items[i]
                items[i] = items[p]
                items[p] = tmp
                i = p
            } else {
                break
            }
        }
    }

    pop = ():>T? => {
        if items.length =? 0 return none
        let top = items[0]
        let last = items.pop
        if items.length >? 0 {
            items[0] = last
            let i:int64 = 0
            loop true {
                let left = 2 * i + 1
                if left >=? items.length break
                let right = left + 1
                let best = left
                if right <? items.length and less(items[right] items[left]) {
                    best = right
                }
                if less(items[best] items[i]) {
                    let tmp = items[i]
                    items[i] = items[best]
                    items[best] = tmp
                    i = best
                } else {
                    break
                }
            }
        }
        return top
    }
]

main = ():>void => {
    let h = BinaryHeap<int64>[less=(a:int64 b:int64):>bool & no_effects => a <? b]
    loop x in [50 10 40 20 30 5 15 25] {h.push(x)}
    # Snapshot h before mutating in a loop to verify hoisted COW detaches cleanly.
    let snap = h
    h.push(1)
    let out:array<int64> = []
    loop true {
        let v = h.pop
        if v is? none break
        out.push(v)
    }
    let out2:array<int64> = []
    loop true {
        let v = snap.pop
        if v is? none break
        out2.push(v)
    }
    printl("{out} | {out2}")
}
''', encoding='utf-8')
    out = tmp_path / 'heap_devirt'
    built = subprocess.run([compiler, 'build', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.strip() == '[1 5 10 15 20 25 30 40 50] | [5 10 15 20 25 30 40 50]'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_closure_field_fnref_and_capturing_lambda(compiler, tmp_path, flags):
    src = tmp_path / 'fnref_and_cap.dewy'
    src.write_text('''
$runtime_checks

add_pair = (a:int64 b:int64):>int64 => a + b * 2

FnHolder:type = [op:((int64 int64):>int64)]
CapHolder:type = [fn:((int64):>int64)]

make_cap = (bias:int64):>CapHolder => {
    CapHolder[fn=(x:int64):>int64 => x + bias]
}

main = ():>void => {
    let fh = FnHolder[op=@add_pair]
    let c1 = make_cap(10)
    let c2 = make_cap(100)
    printl("{fh.op(3 4)} {c1.fn(5)} {c2.fn(5)}")
}
''', encoding='utf-8')
    out = tmp_path / 'fnref_and_cap'
    built = subprocess.run([compiler, 'build', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.strip() == '11 15 105'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_closure_field_poisoning_cases(compiler, tmp_path, flags):
    src = tmp_path / 'poison.dewy'
    src.write_text('''
$runtime_checks

MultiBox:type = [f:((int64):>int64)]
ReassignBox:type = [f:((int64):>int64)]
MutArgBox:type = [f:((int64):>int64)]

swap_fn = (@cb:((int64):>int64)):>void => {
    cb = (x:int64):>int64 => x * 10
}

main = ():>void => {
    let m1 = MultiBox[f=(x:int64):>int64 => x + 1]
    let m2 = MultiBox[f=(x:int64):>int64 => x + 2]
    let r = ReassignBox[f=(x:int64):>int64 => x + 3]
    let r_before = r.f(10)
    r.f = (x:int64):>int64 => x + 30
    let r_after = r.f(10)
    let ma = MutArgBox[f=(x:int64):>int64 => x + 4]
    let ma_before = ma.f(10)
    swap_fn(@ma.f)
    let ma_after = ma.f(10)
    printl("{m1.f(10)} {m2.f(10)} {r_before} {r_after} {ma_before} {ma_after}")
}
''', encoding='utf-8')
    out = tmp_path / 'poison'
    built = subprocess.run([compiler, 'build', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.strip() == '11 12 13 40 14 100'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_uniq_fields_loop_escape_preserves_cow(compiler, tmp_path, flags):
    src = tmp_path / 'uniq_escape.dewy'
    src.write_text('''
$runtime_checks

Buf:type = [
    xs:array<int64> = []

    mutate_with_snapshot = ():>array<int64> => {
        let saved:array<int64> = []
        loop i in [0..xs.length) {
            if i =? 2 {saved = xs}
            xs[i] = xs[i] + 100
        }
        saved
    }
]

main = ():>void => {
    let b = Buf[xs=[1 2 3 4]]
    let snap = b.mutate_with_snapshot
    printl("{snap} | {b.xs}")
}
''', encoding='utf-8')
    out = tmp_path / 'uniq_escape'
    built = subprocess.run([compiler, 'build', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.strip() == '[101 102 3 4] | [101 102 103 104]'
