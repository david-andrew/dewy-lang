"""compiler/facts_compare.dewy and compiler/facts_arith.dewy: a sum or difference compared and then
computed again over unchanged operands is the same value, as if it had been named first."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_soft_runtime_preconditions import obligations
from tests.waiting import patience

ARMS = '''$runtime_checks
f=(xs:array<int64> i:int64 j:int64):>int64=>{{
    let n:int64=xs.length
    if i >=? 0 and j >=? 0 and i <? n {{
        {body}
    }}
    return 0
}}
main=()=>printl(f([1 2 3] 1 0))
'''

PROVED = [
    # if/else expression arms: the compared copy and the used copy
    'let lim=if n-i <? 5 {n-i} else {5} let k:int64=0 loop k <? lim {if xs[i+k] =? 0 {return k} k+=1}',
    # statement form
    'let lim:int64=5 if n-i <? 5 {lim=n-i} let k:int64=0 loop k <? lim {if xs[i+k] =? 0 {return k} k+=1}',
    # a difference of a difference, `a - b - c`
    'if n-i-j >? 0 {let d=n-i-j return xs[n-d]}',
    'let t=if n-i-1 <? j {n-i-1} else {j} return xs[i+t]',
    # sums
    'let lim=if i+j <? n {i+j} else {n} let k:int64=0 loop k <? lim {if xs[k] =? 0 {return k} k+=1}',
    'let lim:int64=0 if i+j <? n {lim=i+j} return xs[lim]',
]


@pytest.mark.parametrize('body', PROVED)
def test_repeated_expression_proves(compiler, tmp_path, body):
    assert obligations(compiler, tmp_path, ARMS.format(body=body)) == []


# The operand p changes between the compared `n-p` and the used one: the second is a
# new value, and the loop reading from the old position q keeps its check.
CHANGED = '''$runtime_checks
{extra}f=(xs:array<int64> i:int64):>int64=>{{
    let n=xs.length
    if i <? 0 {{return 0}}
    let p=i
    let q=i
    let lim:int64=0
    if n-p <? 100 {{
{change}
        lim=n-p
    }}
    let s:int64=0
    let k:int64=0
    loop k <? lim {{s+=xs[q+k] k+=1}}
    s
}}
main=()=>printl(f([1 2 3 4 5] 2))
'''


def index_sites(lines):
    return [line for line in lines if 'xs[q + k]` needs' in line]


def test_unchanged_operand_proves(compiler, tmp_path):
    assert index_sites(obligations(compiler, tmp_path, CHANGED.format(change='', extra=''))) == []


@pytest.mark.parametrize('change, extra', [
    ('        p-=2', ''),
    ('        dec(@p)', 'dec=(@x:int64):>void=>{x-=2}\n'),
    ('        let d=($capture @p):>void=>{p-=2}\n        d()', ''),
    ('        {\n            defer p-=2\n        }', ''),
])
def test_changed_operand_keeps_the_check(compiler, tmp_path, change, extra):
    src = CHANGED.format(change=change, extra=extra)
    assert index_sites(obligations(compiler, tmp_path, src)), src
    ran = run(compiler, tmp_path, src)
    assert ran.returncode == 101, ran.stdout + ran.stderr


GLOBAL = '''$runtime_checks
let g:int64=2
dec=():>void=>{g-=2}
f=(xs:array<int64>):>int64=>{
    let n=xs.length
    if g <? 0 {return 0}
    let q=g
    let lim:int64=0
    if n-g <? 100 {
        dec()
        lim=n-g
    }
    let s:int64=0
    let k:int64=0
    loop k <? lim {s+=xs[q+k] k+=1}
    s
}
main=()=>printl(f([1 2 3 4 5]))
'''


def test_a_call_writing_the_operand_keeps_the_check(compiler, tmp_path):
    assert index_sites(obligations(compiler, tmp_path, GLOBAL))
    assert not index_sites(obligations(compiler, tmp_path, GLOBAL.replace('        dec()\n', '')))


def test_a_loop_backedge_changing_the_operand_keeps_the_check(compiler, tmp_path):
    src = '''$runtime_checks
f=(xs:array<int64> i:int64):>int64=>{
    let n=xs.length
    if i <? 0 {return 0}
    let p=i
    let q=i
    let lim:int64=0
    let small=false
    loop t in [0..2) {
        if t =? 0 {small=n-p <? 100}
        else if small {lim=n-p}
        p-=2
    }
    let s:int64=0
    let k:int64=0
    loop k <? lim {s+=xs[q+k] k+=1}
    s
}
main=()=>printl(f([1 2 3 4 5] 2))
'''
    assert index_sites(obligations(compiler, tmp_path, src))


def test_overflow_stays_its_own_obligation(compiler, tmp_path):
    src = '''$runtime_checks
f=(a:int64 b:int64):>int64=>{let lim=if a-b <? 5 {a-b} else {5} return lim}
main=()=>printl(f(int64.min 1))
'''
    assert any('fits in int64' in line for line in obligations(compiler, tmp_path, src))
    ran = run(compiler, tmp_path, src)
    assert ran.returncode == 101, ran.stdout + ran.stderr


def test_match_loop_builds_without_checks(compiler, tmp_path):
    # (no `$runtime_checks`: every check must be proved for the build to succeed)
    src = '''count=(src:array<uint8> i:int64 cand:int64):>int64=>{
    let n=src.length
    if i <? 0 or i >=? n or cand <? 0 or cand >=? i {return 0}
    let mlen:int64=0
    let limit:int64=if n-i <? 127 {n-i} else {127}
    loop mlen <? limit and src[cand+mlen] =? src[i+mlen] {mlen+=1}
    return mlen
}
main=()=>printl(count([1 2 3 1 2 3 1] 3 0))
'''
    ran = run(compiler, tmp_path, src)
    assert ran.returncode == 0 and ran.stdout.strip() == '4', ran.stdout + ran.stderr


def run(compiler, tmp_path, source):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    binary = tmp_path / 'main'
    built = subprocess.run([compiler, 'build', path, '-o', binary], capture_output=True, text=True,
                           timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    return subprocess.run([binary], capture_output=True, text=True, timeout=patience(60))
