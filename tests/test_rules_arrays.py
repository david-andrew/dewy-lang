"""Rules about arrays and matrices that once claimed too much. Each section holds programs the
prover must reject (`!`), because they go out of bounds or store a value that does not fit, and
near ones it must accept (`=`, with what they print)."""
import re
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAMS = ''

# Summing integers along an axis gives exact totals: the element type does not hold them.
PROGRAMS += r'''
### axis-sum-word = [9223372036854775808/2]
main = () => {
    let m:array<int64 length=[2 2]> = [9223372036854775807 1; 1 1]
    printl("{sum(m 0)}")
}
### axis-sum-unsigned = [18446744073709551616/0]
main = () => {
    let m:array<uint64 length=[2 2]> = [18446744073709551615 1; 0 0]
    printl("{sum(m 1)}")
}
### axis-sum-narrow = [200/200]
main = () => {
    let m:array<int8 length=[2 2]> = [100 100; 100 100]
    printl("{sum(m 1)}")
}
### axis-sum-refined = [3/4]
main = () => {
    let m:array<0|1|2 length=[2 2]> = [1 2; 2 2]
    printl("{sum(m 1)}")
}
### axis-sum-literals = [4/5]
main = () => {
    let m:array<2|3 length=[2 2]> = [2 2; 2 3]
    printl("{sum(m 0)}")
}
### axis-sum-bits = [2/1/1]
main = () => {
    let m:array<0|1 length=[2 3]> = [1 0 1; 1 1 0]
    printl("{sum(m 0)}")
}
### axis-sum-empty = [0/0/0]/[]
main = () => {
    let m:array<int64 length=[_ _]> = zeros<int64>(0 3)
    printl("{sum(m 0)} {sum(m 1)}")
}
### axis-sum-float = [3.0/4.5]
main = () => {
    let m:array<float64 length=[2 2]> = [1.0 2.0; 2.0 2.5]
    printl("{sum(m 1)}")
}
### axis-sum-store !
main = () => {
    let m:array<int64 length=[2 2]> = [9223372036854775807 1; 1 1]
    let total:int64 = sum(m 0)[0]
    printl("{total}")
}
'''

# Running totals and differences of 64-bit integers are exact too.
PROGRAMS += r'''
### cumsum-word = [9223372036854775807/9223372036854775808]
main = () => {
    let xs:array<int64> = [9223372036854775807 1]
    printl("{xs.cumsum}")
}
### diff-word = [18446744073709551614]
main = () => {
    let xs:array<int64> = [(-9223372036854775807) 9223372036854775807]
    printl("{xs.diff}")
}
### cumsum-index = 6/1
main = () => {
    let xs:array<int64> = [3 1 2]
    printl("{xs.cumsum[2]} {xs.diff[1]}")
}
### cumsum-store !
main = () => {
    let xs:array<int64> = [9223372036854775807 1]
    let total:int64 = xs.cumsum[1]
    printl("{total}")
}
'''

# `zeros` and `resize` make elements no one gave: their zero value must belong to the type.
PROGRAMS += r'''
### zeros-record !
R:type = [x:int64<(>=? 1)>]
main = () => {
    let xs = zeros<R>(2)
    printl(5 // xs[0].x)
}
### zeros-record-grid !
R:type = [x:int64<(>=? 1)>]
main = () => {
    let xs:array<R length=[_ _]> = zeros(2 2)
    printl(5 // xs[0 0].x)
}
### zeros-nested !
A:type = [x:int64<(>=? 1)>]
B:type = [a:A y:int]
main = () => {
    let xs = zeros<B>(2)
    printl(5 // xs[1].a.x)
}
### zeros-tuple !
main = () => {
    let xs = zeros<[int64<(>=? 1)> int]>(2)
    printl(5 // xs[0][0])
}
### zeros-fixed !
main = () => {
    let xs = zeros<array<int64<(>=? 1)> length=2>>(2)
    printl(5 // xs[0][0])
}
### zeros-union !
A:type = [x:int64<(>=? 1)>]
B:type = [y:int]
main = () => {
    let xs = zeros<A|B>(2)
    printl(xs.length)
}
### zeros-rational !
main = () => {
    let xs = zeros<rational<(>? 0)>>(2)
    printl(xs.length)
}
### zeros-function !
main = () => {
    let xs = zeros<(int:>int)>(2)
    printl(xs[0](1))
}
### resize-function !
main = () => {
    let xs:array<(int:>int)> = []
    xs.resize(2)
    printl(xs[0](1))
}
### resize-function-field !
R:type = [f:(int:>int)]
main = () => {
    let xs:array<R> = []
    xs.resize(2)
    printl((xs[0].f)(1))
}
### zeros-default = 3/2/none/0
R:type = [x:int64<(>=? 1)>=3 y:int64<(>=? 1)>? z:array<int64<(>=? 1)>>]
main = () => {
    let xs = zeros<R>(2)
    printl("{xs[0].x} {xs.length} {xs[1].y} {xs[0].z.length}")
}
### zeros-plain = 0/0/0/3
R:type = [x:int64 y:0..4]
S:type = [x:int64 y:int]
main = () => {
    let xs = zeros<R>(2)
    let ys:array<S> = []
    ys.resize(3)
    printl("{xs[0].x} {xs[1].y} {ys[2].y} {ys.length}")
}
'''

# A loop may run its body no time: what a call in it leaves behind holds after the loop only if it
# held before. `insert` and a helper that fills its `@` array on every return leave it nonempty.
PROGRAMS += r'''
### loop-insert !
f = (ps:array<int64>):>void => {
    loop q in ps {ps.insert(q 0)}
    printl(ps[0])
}
main = () => {f([1]) f([])}
### loop-insert-range !
f = (ps:array<int64> n:int64):>void => {
    if ps.length <=? 3 {
        loop i in [0..n) {ps.insert(1 0)}
        printl(ps[0])
    }
}
main = () => {f([1] 1) f([] 0)}
### loop-fill !
grow = (@xs:array<int64>):>void => {xs = [1 2]}
f = (ps:array<int64> s:array<int64>):>void => {
    if ps.length <=? 3 {
        loop q in s {grow(@ps)}
        printl(ps[0])
    }
}
main = () => {f([1] [1]) f([] [])}
### loop-insert-field !
R:type = [xs:array<int64>]
f = (r:R s:array<int64>):>void => {
    if r.xs.length <=? 3 {
        loop q in s {r.xs.insert(q 0)}
        printl(r.xs[0])
    }
}
main = () => {f(R[xs=[1]] [1]) f(R[xs=[]] [])}
### loop-fill-clear !
grow = (@xs:array<int64>):>void => {xs = [1 2]}
f = (ps:array<int64> s:array<int64>):>void => {
    if ps.length >? 0 {
        loop q in s {grow(@ps) ps.clear()}
        printl(ps[0])
    }
}
main = () => {f([1] []) f([2] [1])}
### loop-fill-kept = 1/2/1
grow = (@xs:array<int64>):>void => {xs = [1 2]}
f = (ps:array<int64> s:array<int64>):>void => {
    if ps.length >? 0 {
        loop q in s {grow(@ps)}
        printl(ps[0])
    }
}
main = () => {f([1] [1]) f([2] []) f([2] [1])}
### loop-insert-field-kept = 1/1
R:type = [xs:array<int64>]
f = (r:R s:array<int64>):>void => {
    if r.xs.length >? 0 {
        loop q in s {r.xs.insert(q 0)}
        printl(r.xs[0])
    }
}
main = () => {f(R[xs=[1]] []) f(R[xs=[2]] [1])}
### fill-once = 1
grow = (@xs:array<int64>):>void => {xs = [1 2]}
f = (ps:array<int64>):>void => {
    grow(@ps)
    printl(ps[0])
}
main = () => {f([])}
'''

# An arm the facts show cannot run has nothing to prove, in a release build (`release-`) as in others.
PROGRAMS += r'''
### release-dead-arm = ok
f = (n:int64):>void => {
    if n >? 3 and n <? 2 {let k:int64 = n - 1 printl(k)} else {printl("ok")}
}
main = () => f(2)
### release-dead-loop = 0
main = () => {
    let s = ""
    let w = 0
    loop w <? s.length {printl("{s[s.length - 1]}") w += 1}
    printl(w)
}
### release-live-arm !
f = (n:int64):>void => {
    if n >? 3 or n <? 2 {let k:int64 = n - 1 printl(k)}
}
main = () => f(5)
'''

# A matrix's extents in any order multiply to its element count.
PROGRAMS += r'''
### reshape-turned = [3/2]/[2/3]
f = (m:array<int length=[h w]>):>void => {
    let r = reshape(m w h)
    let q = reshape(flatten(m) h w)
    printl("{r.length} {q.length}")
}
main = () => f(fill(1 2 3))
### reshape-stored = [4/2/3]/30
f = (m:array<int length=[a b c]>):>void => {
    let xs = flatten(m)
    if xs.length >? 0 {xs[0] = 7}
    let r = reshape(xs c a b)
    printl("{r.length} {sum(r)}")
}
main = () => f(fill(1 2 3 4))
### reshape-repeated !
f = (m:array<int length=[h w]>):>void => {
    let r = reshape(m w w)
    printl("{r.length}")
}
main = () => f(fill(1 2 3))
### reshape-grown !
f = (m:array<int length=[h w]>):>void => {
    let xs = flatten(m)
    xs.push(1)
    let r = reshape(xs h w)
    printl("{r.length}")
}
main = () => f(fill(1 2 3))
### reshape-other !
f = (m:array<int length=[h w]> xs:array<int>):>void => {
    if xs.length =? m.length[0] {
        let r = reshape(xs h w)
        printl("{r.length}")
    }
}
main = () => f(fill(1 2 3) [1 2])
'''


PARTS = re.split(r'^### (.*)$', PROGRAMS, flags=re.M)[1:]
CASES = {head.split()[0]: (head.split()[1], head.split(maxsplit=2)[2:], source)
         for head, source in zip(PARTS[::2], PARTS[1::2])}
assert len(CASES) * 2 == len(PARTS)


@pytest.mark.parametrize('name', CASES)
def test_array_rule(compiler, tmp_path, name):
    kind, expected, source = CASES[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    build = ['build', '--release'] if name.startswith('release-') else ['--internal-proof-check', 'build']
    result = subprocess.run([str(compiler), *build, str(path), '-o', str(tmp_path / name)],
                            capture_output=True, text=True, timeout=patience(60))
    if kind == '!':
        assert result.returncode != 0
        assert re.search('cannot prove|refuted|not in bounds|zero value', result.stderr), result.stderr
        return
    assert result.returncode == 0, result.stderr
    ran = subprocess.run([str(tmp_path / name)], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout.split()) == (0, ''.join(expected).split('/')), ran.stderr
