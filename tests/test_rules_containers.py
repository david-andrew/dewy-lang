"""Rules about containers that once claimed too much. Each section holds programs the prover
must reject (`!`), because they go out of bounds or miss a key, and near ones it must accept
(`=`, with what they print)."""
import re
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAMS = ''

# A dictionary key under a wrapping conversion is not the key it converts.
PROGRAMS += r'''
### convkey-wrap !
f = (x:int64) => {
    let d:dict<int64 int64> = []
    d[x] = 1
    printl(d[int64(int8<overflow='wrap'>(x))])
}
main = () => f(300)
### convkey-wrap2 !
f = (x:int64) => {
    let d:dict<int8<overflow='wrap'> int64> = []
    d[int8<overflow='wrap'>(x)] = 1
    let e:dict<int64 int64> = []
    e[int64(int8<overflow='wrap'>(x))] = 1
    printl(e[x])
}
main = () => f(300)
### convkey-if !
f = (x:int64) => {
    let d = [44 -> 1]
    if x in? d {printl("in")}
    if int64(int8<overflow='wrap'>(x)) in? d {printl(d[x])}
}
main = () => f(300)
### convkey-ensure !
main = () => {
    let d:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop x in xs { d[int64(int8<overflow='wrap'>(x))] = 1 }
    loop x in xs { printl(d[x]) }
}
### kk-conv !
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[int64(int8<overflow='wrap'>(x))] = 1 dst[x] = 1 }
    loop k in src.keys { printl(dst[k]) }
}
### kk-conv2 !
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[x] = 1 dst[int64(int8<overflow='wrap'>(x))] = 1 }
    loop k in src.keys { printl(dst[k]) }
}
### vk-conv !
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[x] = int64(int8<overflow='wrap'>(x)) dst[x] = 1 }
    loop [k v] in src { printl(dst[v]) }
}
### kk-ok = 1/1
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[x] = 1 dst[x] = 1 }
    loop k in src.keys { printl(dst[k]) }
}
### vk-ok = 1
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[1] = x dst[x] = 1 }
    loop [k v] in src { printl(dst[v]) }
}
'''

# A range loop's stores cover its range only when neither the position nor the offset changes in the loop.
PROGRAMS += r'''
### rc-shiftvar2 !
main = () => {
    let d:dict<int64 int64> = []
    loop x in [0..5) { x += 5 d[x] = 1 }
    loop i in [0..5) { printl(d[i]) }
}
### rc-j !
main = () => {
    let d:dict<int64 int64> = []
    let j:int64 = 0
    loop x in [0..5) { d[x+j] = 1 j += 1 }
    loop i in [0..5) { printl(d[i+j]) }
}
### rc-j2 !
main = () => {
    let d:dict<int64 int64> = []
    let j:int64 = 0
    loop x in [0..5) { d[x+j] = 1 j = 7 }
    loop i in [0..5) { printl(d[i+j]) }
}
### rc-nestedy !
main = () => {
    let d:dict<int64 int64> = []
    loop y in [0..5) { y += 3 loop x in [y..y+3] { d[x] = 1 } }
    loop i in [0..7] { printl(d[i]) }
}
### rc-ok2 = 1/1/1/1/1
main = () => {
    let d:dict<int64 int64> = []
    loop x in [0..5) { d[x] = 1 }
    loop i in [0..5) { printl(d[i]) }
}
### rc-nested = 1/1/1/1/1/1/1/1
main = () => {
    let d:dict<int64 int64> = []
    loop y in [0..5) { loop x in [y..y+3] { d[x] = 1 } }
    loop i in [0..7] { printl(d[i]) }
}
'''

# A validating loop bounds elements only by what the loop leaves alone.
PROGRAMS += r'''
### va-pop !
f = (xs:array<int64> ys0:array<int64>) => {
    let ys = ys0
    loop x in xs { if x <? 0 or x >=? ys.length {return} ys.pop(); }
    loop x in xs { printl(ys[x]) }
}
main = () => f([2 1] [1 2 3])
### va-assign !
f = (xs:array<int64> ys0:array<int64>) => {
    let ys = ys0
    loop x in xs { if x <? 0 or x >=? ys.length {return} ys = [7] }
    loop x in xs { printl(ys[x]) }
}
main = () => f([2 0] [1 2 3])
### va-n !
f = (xs:array<int64> ys:array<int64> k:int64) => {
    let n = ys.length
    let m:int64 = 100
    loop x in xs { if x <? 0 or x >=? m {return} m = k }
    if m <=? ys.length {loop x in xs { printl(ys[x]) }}
}
main = () => f([50 1] [1 2 3] 2)
### va-rowlen2 !
f = (g:array<array<int64>> r0:array<int64>) => {
    let r = r0
    loop x in g { if x.length not=? r.length {return} r.push(1) }
    loop i in [0..r.length) {loop x in g { printl(x[i]) }}
}
main = () => f([[1 2] [1 2 3]] [4 5])
### va-lend !
cut = (@y:array<int64>):>void => {y = [1]}
f = (xs:array<int64> ys0:array<int64>) => {
    let ys = ys0
    loop x in xs { if x <? 0 or x >=? ys.length {return} cut(@ys) }
    loop x in xs { printl(ys[x]) }
}
main = () => f([2 0] [1 2 3])
### va-ok = 1/2
f = (xs:array<int64> ys:array<int64>) => {
    loop x in xs { if x <? 0 or x >=? ys.length {return} }
    loop x in xs { printl(ys[x]) }
}
main = () => f([0 1] [1 2 3])
'''

# An index kept in bounds through a worklist or a dictionary is checked at every store, also on the way out of the loop.
PROGRAMS += r'''
### ar-exitpath !
f = (x:int64) => {
    let arr:array<int64> = [1 2 3]
    let st:array<int64> = [0]
    let n:int64 = 0
    loop st.length >? 0 {
        let i = st.pop()
        printl(arr[i])
        n += 1
        if n <? 3 {st.push(n)}
        if n =? x {
            st.push(100)
            let j = st[st.length-1]
            printl(arr[j])
            break
        }
    }
}
main = () => f(1)
### ar-exitfor !
f = (x:int64) => {
    let arr:array<int64> = [1 2 3]
    let st:array<int64> = [0 1 2]
    loop n in [0..3) {
        if st.length >? 0 { let i = st.pop() printl(arr[i]) }
        st.push(n)
        if n =? x {
            st.push(100)
            st.push(n)
            let j = st[st.length-2]
            printl(arr[j])
            break
        }
    }
}
main = () => f(1)
### ar-pairpath !
f = (x:int64) => {
    let grid:array<array<int64>> = [[1 2 3] [4 5 6]]
    let st:array<[int64 int64]> = [[int64(0) int64(0)]]
    let n:int64 = 0
    loop st.length >? 0 {
        let [r c] = st.pop()
        printl(grid[r].length)
        n += 1
        if n <? 2 {st.push([n n])}
        if n =? x {
            st.push([int64(100) n])
            st.push([n n])
            let [a b] = st[st.length-2]
            printl(grid[a].length)
            break
        }
    }
}
main = () => f(1)
### ar-dictexit !
f = (x:int64) => {
    let nodes:array<int64> = [0]
    let ids:dict<string int64> = []
    loop w in ["a" "b" "a"] {
        if w not in? ids { nodes.push(1) ids[w] = nodes.length - 1 }
        printl(nodes[ids[w]])
        if x =? 1 {
            ids["q"] = 50
            ids["z"] = 0
            printl(nodes[ids["q"]])
            break
        }
    }
}
main = () => f(1)
### ar-dictexit2 !
f = (x:int64 k:string) => {
    let nodes:array<int64> = [0]
    let ids:dict<string int64> = []
    loop w in ["a" "b" "a"] {
        if w not in? ids { nodes.push(1) ids[w] = nodes.length - 1 }
        printl(nodes[ids[w]])
        if x =? 1 {
            ids["q"] = 50
            if k in? ids {printl(nodes[ids[k]])}
            break
        }
    }
}
main = () => f(1 "q")
### ar-ok = 1/2/3
main = () => {
    let arr:array<int64> = [1 2 3]
    let st:array<int64> = [0]
    let n:int64 = 0
    loop st.length >? 0 {
        let i = st.pop()
        printl(arr[i])
        n += 1
        if n <? 3 {st.push(n)}
    }
}
'''

# A match stored into find_all's result has its own groups and place in its own text.
PROGRAMS += r'''
### gm-weak !
f = (s:string t:string j:int64) => {
    let ms = s.find_all(regex("(a)(b)"))
    let ns = t.find_all(regex("c"))
    if j >=? 0 and j <? ms.length and ns.length >? 0 {
        ms[j] = ns[0]
        loop m in ms {printl(m.groups[1])}
    }
}
main = () => f("ab" "xxxc" 0)
### gm-weakview !
f = (s:string t:string j:int64) => {
    let ms = s.find_all(regex("(a)(b)"))
    let ns = t.find_all(regex("c"))
    if j >=? 0 and j <? ms.length and ns.length >? 0 {
        ms[j] = ns[0]
        loop m in ms {printl(s.byte_slice(m.start m.end))}
    }
}
main = () => f("ab" "xxxc" 0)
### gm-weakfield !
f = (s:string j:int64) => {
    let ms = s.find_all(regex("(a)(b)"))
    if j >=? 0 and j <? ms.length {
        ms[j].groups = []
        loop m in ms {printl(m.groups[1])}
    }
}
main = () => f("ab" 0)
### gm-weakfield2 !
f = (s:string j:int64) => {
    let ms = s.find_all(regex("(a)(b)"))
    if j >=? 0 and j <? ms.length {
        ms[j].end = 50
        loop m in ms {printl(s.byte_slice(m.start m.end))}
    }
}
main = () => f("ab" 0)
### gm-loopstore !
f = (s:string t:string) => {
    let ms = s.find_all(regex("(a)(b)"))
    let ns = t.find_all(regex("c"))
    if ns.length >? 0 {
        loop i in [0..ms.length) {ms[i] = ns[0]}
        loop m in ms {printl(m.groups[1])}
    }
}
main = () => f("ab" "xxxc")
### gm-ok = b/ab
f = (s:string) => {
    let ms = s.find_all(regex("(a)(b)"))
    loop m in ms {printl(m.groups[1]) printl(s.byte_slice(m.start m.end))}
}
main = () => f("ab")
'''

# A set drops repeated elements, so its length no longer bounds them.
PROGRAMS += r'''
### sc !
main = () => {
    let s = set[2 2 2]
    let c = s.values
    if c.length >? 0 {let q = c[0] if q <? 5 {printl(c[q])}}
}
### sd !
main = () => {
    let s = set[1 1]
    let c = s.sorted
    if c.length >? 0 {printl(c[c[0]])}
}
'''

# pad_end reaches its width even after a character that takes the next one into itself.
PROGRAMS += r'''
### pad-prepend-ok = 3/4/3/3/2
f = (s:string w:int64) => {
    let t = s.pad_end(w)
    printl(t.length)
    if s.length <=? 2 and w =? 3 {if t[2] =? "x" {printl("no")}}
}
main = () => {f("\u{0600}" 3) f("a\u{0600}" 4) f("\u{e9}" 3) f("abc" 2) f("ab" 0)}
'''

# An N-D array with one unknown extent holds that many elements only if the others are ones.
PROGRAMS += r'''
### mk-flat !
f = (n:int64<(>=? 0) (<? 100)>) => {
    let ys = fill(5 n)
    let g = zeros<int64>(n 4)
    let q = flatten(g)
    if q.length >? 0 { printl(ys[q.length - 1]) }
}
main = () => f(3)
### mk-reshape !
f = (n:int64<(>? 0) (<? 100)>) => {
    let g = zeros<int64>(n 4)
    let r = reshape(g 1 n)
    printl(r.length)
}
main = () => f(3)
### mk-flat3 !
f = (rows:array<int64>) => {
    let g = [rows; rows; rows]
    let q = flatten(g)
    if q.length >? 0 { printl(rows[q.length - 1]) }
}
main = () => f([1 2])
### mk-flat-ok = 5
f = (n:int64<(>=? 0) (<? 100)>) => {
    let ys = fill(5 n)
    let q = flatten(zeros<int64>(n 1))
    if q.length >? 0 { printl(ys[q.length - 1]) }
}
main = () => f(3)
### mk-flat-ok2 = 5
f = (n:int64<(>=? 0) (<? 100)>) => {
    let ys = fill(5 n)
    let q = flatten(zeros<int64>(1 n))
    if q.length >? 0 { printl(ys[q.length - 1]) }
}
main = () => f(3)
'''

# A store or read through an index list, mask or range checks its positions whatever the elements are.
PROGRAMS += r'''
### pick-ref !
f = (@p:array<int64<v => v <? 1>>) => { p[[7]] = 0  printl(p) }
main = () => { let q:array<int64<v => v <? 1>> = [0 0]  f(@q) }
### pick-self !
f = (@p:array<int64<v => v <? p.length>>) => { p[[7]] = 0  printl(p) }
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  f(@q) }
### pick-fns-read !
f = (p:array<(():>int)>) => { let r = p[[7]]  printl(r.length) }
main = () => { let q:array<(():>int)> = [() => 1]  f(q) }
### pick-rows !
f = (p:array<array<int>>) => { let r = p[[7]]  printl(r.length) }
main = () => { f([[1]]) }
### pick-rows-store !
f = (@p:array<array<int>>) => { p[[7]] = [1] }
main = () => { let q = [[1]]  f(@q) }
### pick-fixed-ref !
f = (@p:array<int64<(>=? 0)> length=2>) => { p[[7]] = 1 }
main = () => { let q:array<int64<(>=? 0)> length=2> = [1 2]  f(@q) }
### range-refined !
f = (@p:array<int64<(>=? 0)>> r:IntRange) => { p[r] = 5  printl(p) }
main = () => { let q:array<int64<(>=? 0)>> = [1 2]  f(@q [0..9]) }
### mask-refined !
f = (@p:array<int64<(>=? 0)>> m:array<bool>) => { p[m] = 5  printl(p) }
main = () => { let q:array<int64<(>=? 0)>> = [1 2]  f(@q [true]) }
### vals-refined-arr !
f = (@p:array<int64<(>=? 0)>> v:array<int64<(>=? 0)>>) => { if p.length >=? 2 { p[[0 1]] = v }  printl(p) }
main = () => { let q:array<int64<(>=? 0)>> = [1 2]  f(@q [7]) }
### rows-alias !
f = (@q:array<array<int>> xs:array<int>) => { if q.length =? 2 and q[0].length =? 5 { q[[0]] = xs  printl(q[0][4]) } }
main = () => { let q = [[1 2 3 4 5] [0]]  f(@q [1]) }
### own-pick-copy-store !
let drops:int64=0
Owner=type of [value:int64
    $__drop__=():>void=>{drops+=1}
    $__copy__=():>Owner=>Owner[value]
]
f = (@q:array<Owner>) => { q[[7]] = Owner[1] }
main = () => { let q = [Owner[1]]  f(@q) }
### pick-ref-ok = [1/5]
f = (@p:array<int64<(>=? 0)>>) => { if p.length >? 1 { p[[1]] = 5 }  printl(p) }
main = () => { let q:array<int64<(>=? 0)>> = [1 2]  f(@q) }
### rows-ok = [[5]/[0]]
f = (@q:array<array<int>>) => { if q.length >? 0 { q[[0]] = [5] }  printl(q) }
main = () => { let q = [[0] [0]]  f(@q) }
### rows-mask-ok = [[5]/[5]]
f = (@q:array<array<int>>) => { if q.length =? 2 { q[[true true]] = [5] }  printl(q) }
main = () => { let q = [[0] [0]]  f(@q) }
'''

# Values stored through a range or index list owe a self-length array's bound.
PROGRAMS += r'''
### pick-self-val !
f = (@p:array<int64<v => v <? p.length>>) => { if p.length >? 1 {p[[1]] = 9}  printl(p) }
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  f(@q) }
### range-self !
f = (@p:array<int64<v => v <? p.length>>) => { if p.length >? 1 {p[0..2) = 9}  printl(p) }
main = () => { let q:array<int64<v => v <? q.length>> = [1 1]  f(@q) }
### range-self2 !
f = (@p:array<int64<v => v <? p.length>>) => { if p.length >? 1 {p[0..2) = [0 9]}  printl(p) }
main = () => { let q:array<int64<v => v <? q.length>> = [1 1]  f(@q) }
### mask-self !
f = (@p:array<int64<v => v <? p.length>>) => { if p.length =? 2 {p[[true false]] = 9}  printl(p) }
main = () => { let q:array<int64<v => v <? q.length>> = [1 1]  f(@q) }
### self-local !
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  q[0..2) = 9  printl(q) }
### self-local-arr !
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  q[0..2) = [0 9]  printl(q) }
### self-step !
main = () => { let q:array<int64<v => v <? q.length>> = [0 0 0]  q[0,2..2] = 9  printl(q) }
### alias-range !
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  let r = @q  r[0..2) = 9  printl(q) }
### alias-pick !
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  let r = @q  r[[1]] = 9  printl(q) }
### clos-range !
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  let g = ($capture @q):>void => { if q.length >? 1 { q[0..2) = 9 } }  g()  printl(q) }
### field-self !
R:type = [ix:array<int64<(>=? 0) (<? ix.length)>>]
main = () => { let r = R[[0 1]]  r.ix[0..2) = 9  printl(r.ix) }
### self-local-ok = [1/1]
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  q[0..2) = 1  printl(q) }
### self-local-arr-ok = [1/0]
main = () => { let q:array<int64<v => v <? q.length>> = [0 0]  q[0..2) = [1 0]  printl(q) }
### field-self-ok = [1/1]
R:type = [ix:array<int64<(>=? 0) (<? ix.length)>>]
main = () => { let r = R[[0 1]]  r.ix[0..2) = 1  printl(r.ix) }
### pick-self-ok = [1/0]
f = (@p:array<int64<v => v <? p.length>>) => { if p.length >? 1 {p[[1]] = 0}  printl(p) }
main = () => { let q:array<int64<v => v <? q.length>> = [1 1]  f(@q) }
'''

# A call that removes a key: the key the caller passed, unless the callee gives its parameter another.
PROGRAMS += r'''
### key-ok = 2
del = (@p:Pool<int64> h:Handle):>void => { p.remove(h); }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let b = p.add(2)  del(@p a)  printl(p[b]) }
### key-reassigned !
del = (@p:Pool<int64> h:Handle o:Handle):>void => { h = o  p.remove(h); }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let b = p.add(2)  del(@p a b)  printl(p[b]) }
### key-addr !
st = (@h:Handle o:Handle):>void => { h = o }
del = (@p:Pool<int64> h:Handle o:Handle):>void => { st(@h o)  p.remove(h); }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let b = p.add(2)  del(@p a b)  printl(p[b]) }
### key-loop !
del = (@p:Pool<int64> h:Handle o:Handle):>void => { loop i in [0..2) { p.remove(h);  h = o } }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let b = p.add(2)  del(@p a b)  printl(p[b]) }
### key-field3 !
Body:type = [h:Handle n:int64]
del = (@p:Pool<int64> b:Body o:Handle):>void => { b.h = o  p.remove(b.h); }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let b = p.add(2)  let e = Body[a 1]  del(@p e b)  printl(p[b]) }
'''

# A key is gone after a call only when no path leaves the callee before the removal.
PROGRAMS += r'''
### gone-ok = 5
del = (@p:Pool<int64> h:Handle c:bool):>void => { p.remove(h); }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let xs = [1]  del(@p a true)  if a in? p { printl(xs[xs.length + 3]) }  printl(5) }
### gone-early !
del = (@p:Pool<int64> h:Handle c:bool):>void => { if c { return }  p.remove(h); }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let xs = [1]  del(@p a true)  if a in? p { printl(xs[xs.length + 3]) } }
### gone-loop !
del = (@p:Pool<int64> h:Handle n:int64):>void => { loop i in [0..n) { return }  p.remove(h); }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  let xs = [1]  del(@p a 2)  if a in? p { printl(xs[xs.length + 3]) } }
'''

# A container handed to a callable as a place it may write.
PROGRAMS += r'''
### cb-arg !
del = (@p:Pool<int64> f:((@q:Pool<int64>):>void)):>void => { f(@p) }
main = () => { let p:Pool<int64> = []  let a = p.add(1)  del(@p (@q:Pool<int64>) => q.clear())  printl(p[a]) }
### cb-arg-sib !
W:type = [a:Pool<int64> n:int64]
del = (@w:W f:((@q:W):>void)):>void => { f(@w) }
main = () => { let w = W[[] 1]  let a = w.a.add(1)  del(@w (@q:W) => q.a.clear())  printl(w.a[a]) }
'''

# A call's result as a new member of its container: at every exit, with nothing removing it after.
PROGRAMS += r'''
### fresh-ok = 3
mk = (@p:Pool<int64> x:int64) => { let h = p.add(x)  h }
main = () => { let p:Pool<int64> = []  let h = mk(@p 3)  printl(p[h]) }
### fresh-removed !
mk = (@p:Pool<int64> x:int64) => { let h = p.add(x)  p.remove(h);  h }
main = () => { let p:Pool<int64> = []  let h = mk(@p 3)  printl(p[h]) }
### fresh-early !
mk = (@p:Pool<int64> x:int64 o:Handle):>Handle => { if x >? 2 { return o }  p.add(x) }
main = () => { let p:Pool<int64> = []  let o = p.add(0)  p.remove(o);  let h = mk(@p 3 o)  printl(p[h]) }
### fresh-early-rank !
mk = (@p:Pool<int64> x:int64 o:Handle):>Handle => { if x >? 2 { return o }  p.add(x) }
main = () => { let p:Pool<int64> = []  let o = p.add(0)  let h = mk(@p 3 o)  p.remove(h);  printl(p[o]) }
### fresh-cleared !
mk = (@p:Pool<int64> x:int64) => { let h = p.add(x)  p = []  h }
main = () => { let p:Pool<int64> = []  let h = mk(@p 3)  printl(p[h]) }
### fresh-defer !
mk = (@p:Pool<int64> x:int64) => { defer p.clear()  p.add(x) }
main = () => { let p:Pool<int64> = []  let h = mk(@p 3)  printl(p[h]) }
### fresh-shadow !
mk = (@p:Pool<int64> @q:Pool<int64> x:int64) => { let h = p.add(x)  if x >? 1 { h = q.add(1) }  h }
main = () => { let p:Pool<int64> = []  let q:Pool<int64> = []  q.add(1);  let h = mk(@p @q 3)  printl(p[h]) }
### fresh-local-pool !
mk = (@p:Pool<int64> x:int64) => { let old = p  let h = p.add(x)  p = old  h }
main = () => { let p:Pool<int64> = []  let h = mk(@p 3)  printl(p[h]) }
### del-ok = 3
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
mk = (@w:World) => w.add(3)
main = () => { let w = World[[]]  let b = mk(@w)  printl(w.hp(b)) }
### del-ok2 = 3
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
mk = (@w:World) => { let b = w.add(3)  w.add(4);  b }
main = () => { let w = World[[]]  let b = mk(@w)  printl(w.hp(b)) }
### del-other = 3
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
mk = (@w:World @v:World):>Body => { let b = w.add(3)  v.add(1);  b }
main = () => { let w = World[[]]  let v = World[[]]  let b = mk(@w @v)  printl(w.hp(b)) }
### del-early !
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
mk = (@w:World o:Body c:bool):>Body => { if c { return o }  w.add(3) }
main = () => { let w = World[[]]  let o = w.add(1)  w.kill(o)  let b = mk(@w o true)  printl(w.hp(b)) }
### del-early2 !
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
mk = (@w:World o:Body c:bool):>Body => { let b = w.add(3)  if c { return o }  b }
main = () => { let w = World[[]]  let o = w.add(1)  w.kill(o)  let b = mk(@w o true)  printl(w.hp(b)) }
### del-early3 !
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
mk = (@w:World o:Body):>Body => { loop i in [0..3) { if i =? 2 { return o } }  w.add(3) }
main = () => { let w = World[[]]  let o = w.add(1)  w.kill(o)  let b = mk(@w o)  printl(w.hp(b)) }
### del-defer !
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
mk = (@w:World):>Body => { defer w.things.clear()  w.add(3) }
main = () => { let w = World[[]]  let b = mk(@w)  printl(w.hp(b)) }
### del-byname !
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
st = (@b:Body o:Handle):>void => { b.h = o }
mk = (@w:World o:Handle):>Body => { let b = w.add(3)  st(@b o)  b }
main = () => { let w = World[[]]  let o = w.add(1)  w.kill(o)  let b = mk(@w o.h)  printl(w.hp(b)) }
'''

# A container passed as a global (or as a parameter that may be one), which the callee also writes by its name
# or through a callable.
PROGRAMS += r'''
### global-inside2 !
let g:Pool<int64> = []
wipe = ():>void => { g.clear() }
del = (@p:Pool<int64> h:Handle):>void => { wipe()  p.add(1); }
main = () => { let a = g.add(1)  del(@g a)  printl(g[a]) }
### global-field !
Thing:type=[hp:int64]
World:type=[things:Pool<Thing>]
Body:type=[h:Handle]
contains=(w:World b:Body):>bool=>b.h in? w.things
add=(@w:World hp:int64):>Body<(in? w)>=>Body[w.things.add(Thing[hp])]
hp=(w:World b:Body<(in? w)>):>int64=>w.things[b.h].hp
kill=(@w:World b:Body):>void=>{w.things.remove(b.h);}
let w = World[[]]
other = ():>void => { w.things.clear() }
f = (@v:World):>void => { other()  v.add(4); }
main = () => { let b = w.add(3)  f(@w)  printl(w.hp(b)) }
### ga-pool2 !
let g:Pool<int64> = []
wipe = ():>void => { g.clear() }
k = (@q:Pool<int64>) => { wipe()  q.add(1); }
h = (@q:Pool<int64>) => { let a = q.add(1)  k(@q)  printl(q[a]) }
main = () => { h(@g) }
### ga-result !
let g:Pool<int64> = []
wipe = ():>void => { g.clear() }
mk = (@q:Pool<int64>):>Handle => { let a = q.add(1)  wipe()  a }
main = () => { let a = mk(@g)  printl(g[a]) }
### ga-counter-ok = 1
let n:int64 = 0
let log:array<int64> = []
k = (@q:Pool<int64>) => { n = 3  log.push(1)  q.add(1); }
h = (@q:Pool<int64>) => { let a = q.add(1)  k(@q)  printl(q[a]) }
main = () => { let p:Pool<int64> = []  h(@p) }
### cb-stored !
let g:Pool<int64> = []
B:type = [f:(():>void)]
del = (@p:Pool<int64> b:B):>void => { let f = @b.f  f()  p.add(1); }
main = () => { let a = g.add(1)  del(@g B[() => g.clear()])  printl(g[a]) }
### cb-stored2 !
let g:Pool<int64> = []
B:type = [f:(():>void)]
run = (b:B):>void => { let f = @b.f  f() }
del = (@p:Pool<int64> b:B):>void => { run(b)  p.add(1); }
main = () => { let a = g.add(1)  del(@g B[() => g.clear()])  printl(g[a]) }
### cb-global-f2 !
let g:Pool<int64> = []
let act:(():>void) = () => g.clear()
run = ():>void => { act() }
del = (@p:Pool<int64>):>void => { run()  p.add(1); }
main = () => { let a = g.add(1)  del(@g)  printl(g[a]) }
### cb-lib-pure-ok = 1
let g:Pool<int64> = []
let n:int64 = 0
del = (@p:Pool<int64> xs:array<int64>):>void => { let ys = xs.filter((x:int64) => x >? 1)  p.add(1); }
main = () => { let a = g.add(1)  del(@g [1 2])  printl(g[a]) }
'''

# A callable given to a function that writes nothing itself.
PROGRAMS += r'''
### gf-lambda !
let g:Pool<int64> = []
run = (f:(():>void)):>void => { f() }
main = () => { let a = g.add(1)  run(() => g.clear())  printl(g[a]) }
### gf-ok = 1
let g:Pool<int64> = []
run = (f:((x:int64):>bool)):>bool => f(3)
main = () => { let a = g.add(1)  let b = run((x:int64) => x >? 2)  printl(g[a]) }
'''


PARTS = re.split(r'^### (.*)$', PROGRAMS, flags=re.M)[1:]
CASES = {head.split()[0]: (head.split()[1], head.split(maxsplit=2)[2:], source)
         for head, source in zip(PARTS[::2], PARTS[1::2])}
assert len(CASES) * 2 == len(PARTS)


@pytest.mark.parametrize('name', CASES)
def test_container_rule(compiler, tmp_path, name):
    kind, expected, source = CASES[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    result = subprocess.run([str(compiler), '--internal-proof-check', 'build', str(path), '-o', str(tmp_path / name)],
                            capture_output=True, text=True, timeout=patience(60))
    if kind == '!':
        assert result.returncode != 0
        assert re.search('cannot prove|refuted|not in bounds', result.stderr), result.stderr
        return
    assert result.returncode == 0, result.stderr
    ran = subprocess.run([str(tmp_path / name)], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout.split()) == (0, ''.join(expected).split('/')), ran.stderr
