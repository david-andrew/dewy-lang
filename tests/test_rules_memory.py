"""Rules about storage: a value keeps its contents and its blocks while any name holds it,
whatever is written, moved or freed through another. Each section is a program with the lines
it prints (`=`), or a part of the message that refuses it (`!`)."""
import re
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAMS = ''

# An unpacking, `[a b] = [b a]`, writes each name in it: a name that shares one's old storage
# keeps its own reference (compiler/lower_analysis.dewy), in place or through a call.
PROGRAMS += r'''
### unpack-string = a1 b1 a1 / a1x b1 a1
main = () => {
    let k = 1
    let a = "a{k}"
    let keep = a
    let b = "b{k}"
    [b a] = [a b]
    printl("{b} {a} {keep}")
    b = "{b}x"
    printl("{b} {a} {keep}")
}
### unpack-moved = a1
main = () => {
    let k = 1
    let a = "a{k}"
    let keep = a
    let b = "b{k}"
    [b a] = [a b]
    b = {let t = b; t = "{t}x"; t}
    printl("{keep}")
}
### unpack-array = ["a"] ["b" "x"] ["a" "y"]
main = () => {
    let a = ["a"]
    let keep = a
    let b = ["b"]
    [a b] = [b a]
    a.push("x")
    b.push("y")
    printl("{keep} {a} {b}")
}
### unpack-nested = b1x c1 a1y a1
main = () => {
    let k = 1
    let a = "a{k}"
    let b = "b{k}"
    let c = "c{k}"
    let keep = a
    [[a b] c] = [[b c] a]
    a = "{a}x"
    c = "{c}y"
    printl("{a} {b} {c} {keep}")
}
### unpack-dict = ["a" -> ["1"]] ["b" -> ["2"]] ["a" -> ["9"]]
main = () => {
    let m = ["a"->["1"]]
    let n = ["b"->["2"]]
    let keep = m
    [m n] = [n m]
    n["a"] = ["9"]
    printl("{keep} {m} {n}")
}
### unpack-captured = ["a"] ["a" "x"] ["b" "x"]
main = () => {
    let a = ["a"]
    let b = ["b"]
    let keep = a
    let flip = ($capture @a $capture @b) => { [a b] = [b a]; a.push("x") }
    flip()
    flip()
    printl("{keep} {a} {b}")
}
### unpack-place = ["a"] / ["c" "n"] ["a" "m"] ["a"]
flip = (@a:array<string> @b:array<string>) => {
    let keep = a
    [a b] = [b a]
    a.push("n")
    b.push("m")
    printl("{keep}")
}
main = () => {
    let a = ["a"]
    let b = ["c"]
    let c = a
    flip(@a @b)
    printl("{a} {b} {c}")
}
### unpack-global = ax b1 ax21 b12
let s = "a"
let t = "b"
flip = () => { [s t] = ["{t}1" "{s}2"] }
main = () => {
    s = "{s}x"
    let k = s
    flip()
    let m = s
    flip()
    printl("{k} {m} {s} {t}")
}
### unpack-global-lent = ["a" "z2"] / ["c" "r"] ["a" "z2" "q"]
let xs = ["a"]
let ys = ["c"]
flip = () => { [xs ys] = [ys xs] }
show = (v:array<string>) => {
    flip()
    ys.push("q")
    xs.push("r")
    printl("{v}")
}
main = () => {
    let k = "z{xs.length + 1}"
    xs.push(k)
    show(xs)
    printl("{xs} {ys}")
}
'''

# It also replaces a variable a place is lent from (compiler/place_method_ops.dewy), and the
# function a name stands for, whose effects a contract bounds (compiler/effect_sites.dewy,
# effect_sources.dewy, effect_scan.dewy).
PROGRAMS += r'''
### unpack-lender ! 'acct' lends the place 'a' until its last use
Held = type of [id:int64
    $__drop__ = ():>void => { printl("drop") }
]
Account:type = [
    balance:int64
    lock = () :> @int64 => {
        let guard = Held[1]
        return @balance
    }
]
main = () => {
    let acct = Account[1]
    let other = Account[2]
    let a = @(acct.lock())
    a += 1
    [other acct] = [acct other]
    a += 1
    printl("{acct.balance} {other.balance}")
}
### unpack-function ! in call to takes
let total:int64 = 0
takes = (f:((y:int64):>int64 & no_effects) x:int64):>int64 & no_effects => f(x)
main = () => {
    let f = (y:int64):>int64 => y
    let g = (y:int64):>int64 => {total += y; y}
    [f g] = [@g @f]
    printl("{takes(@f 5)} {total}")
}
### unpack-function-called = 6 50 / 50 6
main = () => {
    let f = (x:int64) => x + 1
    let g = (x:int64) => x * 10
    printl("{f(5)} {g(5)}")
    [f g] = [@g @f]
    printl("{f(5)} {g(5)}")
}
'''

# A snapshot keeps its contents when a loop then writes the array it was taken from: a closure's
# captured value holds the array like a second name (compiler/lower_analysis.dewy).
PROGRAMS += r'''
### closure-snapshot = 1 [9 9 9]
main = () => {
    let k = 1
    let xs = [k 2 3]
    let first = () => xs[0]
    loop i in [0..3) {xs[i] = 9}
    printl("{first()} {xs}")
}
### closure-pushes-snapshot = [1 2 3] [9 9 9]
main = () => {
    let k = 1
    let xs = [k 2 3]
    let seen = [[0]]
    let keep = ($capture @seen) => {seen.push(xs)}
    keep()
    loop i in [0..3) {xs[i] = 9}
    printl("{seen[1]} {xs}")
}
'''

# A narrowed field of a copied record is a use of the copy: the record it was copied from can
# change in between.
PROGRAMS += r'''
### narrowed-field-of-copy = a1
Row:type = [name:string? n:int64]
main = () => {
    let k = 1
    let rows = [Row["a{k}" 1] Row[none 2]]
    let row = rows[0]
    if row.name is? none {return}
    rows[0] = Row["b{k}" 3]
    printl("{row.name}")
}
### narrowed-union-of-copy = a1
Row:type = [name:string|int64 n:int64]
main = () => {
    let k = 1
    let rows = [Row["a{k}" 1] Row[1 2]]
    let row = rows[0]
    if row.name isnt? string {return}
    rows[0] = Row["b{k}" 3]
    printl("{row.name}")
}
### narrowed-field-after-move = a1 a1x
Row:type = [name:string? n:int64]
main = () => {
    let k = 1
    if k =? 1 {
        let row = Row["a{k}" 2]
        if row.name is? none {return}
        let next = row
        if next.name isnt? none {next.name = "{next.name}x"}
        printl("{row.name} {next.name ?? ""}")
    }
}
'''

# In a nested block a variable's last use gives its storage away; not while another copy of it,
# or of a part of it, is still read (compiler/lower_group.dewy).
PROGRAMS += r'''
### two-copies-array = ["a1"] ["a1" "z"]
main = () => {
    let k = 1
    if k =? 1 {
        let xs = ["a{k}"]
        let first = xs
        let second = xs
        second.push("z")
        printl("{first} {second}")
    }
}
### two-copies-string = a1 a1x / a1 a1x
main = () => {
    let k = 1
    loop _ in [0..2) {
        let text = "a{k}"
        let first = text
        let second = text
        second = "{second}x"
        printl("{first} {second}")
    }
}
### element-then-copy = a1 ["q"]
main = () => {
    let k = 1
    if k =? 1 {
        let xs = ["a{k}"]
        let first = xs[0]
        let ys = xs
        ys[0] = "q"
        printl("{first} {ys}")
    }
}
### field-then-copy = a1 a1x
Row:type = [name:string n:int64]
main = () => {
    let k = 1
    if k =? 1 {
        let row = Row["a{k}" 1]
        let name = row.name
        let next = row
        next.name = "{next.name}x"
        printl("{name} {next.name}")
    }
}
### copy-then-assigned = a1 a1x
main = () => {
    let k = 1
    if k =? 1 {
        let out = ""
        let text = "a{k}"
        let first = text
        if k =? 1 {out = text}
        out = "{out}x"
        printl("{first} {out}")
    }
}
'''

# A `lazy` generator keeps the function a parameter gives it, past the caller that made that
# function (compiler/lower_closure_borrow.dewy).
PROGRAMS += r'''
### generator-keeps-function = b1! b1! b1!
each = (f:((x:int64):>string) n:int64):>generator<string> => lazy loop i in [0..n) {f(i)}
make = (k:int64):>generator<string> => {
    let s = "b{k}"
    let f = (x:int64):>string => "{s}!"
    each(@f 3)
}
other = (n:int64):>string => {
    let text = "zz{n}"
    let f = () => "{text}?"
    f()
}
main = () => {
    let g = make(1)
    let used = other(5)
    let out:array<string> = []
    loop x in g {
        out.push(x)
        used = other(used.length)
    }
    printl(out.join(" "))
}
'''

# A `lazy` generator keeps the arrays its names had when it was made: a loop that also writes them
# copies first (compiler/lower_uniqueness.dewy, facts_index_proofs.dewy).
PROGRAMS += r'''
### generator-snapshot-in-loop = [1 2 3] / [0 2 3] / [0 9 3]
main = () => {
    let k = 1
    let xs = [k 2 3]
    loop i in [0..3) {
        let g = lazy (xs... 7)
        xs[i] = i * 9
        let ys:array<int> = []
        loop x in g {if x not=? 7 {ys.push(x)}}
        printl("{ys}")
    }
}
### generator-snapshot-of-place = [1 2 3] / [1 2 9] / [1 9 9]
main = () => {
    let k = 1
    let xs = [k 2 3]
    let n = 2
    loop n >=? 0 {
        let p = @xs
        let g = lazy (p... 7)
        if n <? xs.length {xs[n] = 9}
        let ys:array<int> = []
        loop x in g {if x not=? 7 {ys.push(x)}}
        printl("{ys}")
        n -= 1
    }
}
### generator-snapshot-before-loop = [1 2 3] [0 9 18]
main = () => {
    let k = 1
    let xs = [k 2 3]
    let g = lazy (xs... 7)
    loop i in [0..3) {xs[i] = i * 9}
    let ys:array<int> = []
    loop x in g {if x not=? 7 {ys.push(x)}}
    printl("{ys} {xs}")
}
'''

# What an `$allocator` expression runs may not keep storage of its arena: neither may a generator or
# closure made in it, or in a function it calls, or a function that one names (compiler/arena_ops.dewy).
PROGRAMS += r'''
### arena-generator-keeps ! this changes `kept`, declared outside the expression
$runtime_checks
let kept:array<string> = []
main = () => {
    let a = Arena[]
    let n = $allocator(@a) {
        let g = lazy loop i in [0..3) {kept.push("x{i}"); i}
        let s = 0
        loop x in g {s += x}
        s
    }
    a.reset()
    printl("{kept} {n}")
}
### arena-called-generator-keeps ! `numbers` may keep storage of the arena
$runtime_checks
let kept:array<string> = []
numbers = (n:int64):>generator<int64> => lazy loop i in [0..n) {kept.push("x{i}"); i}
main = () => {
    let a = Arena[]
    let n = $allocator(@a) {let s = 0; loop x in numbers(3) {s += x}; s}
    a.reset()
    printl("{kept} {n}")
}
### arena-called-closure-keeps ! `work` may keep storage of the arena
$runtime_checks
let kept:array<string> = []
run = (f:(():>void)):>void => f()
work = ():>int64 => {run(() => {kept.push("x{kept.length}")}); 1}
main = () => {
    let a = Arena[]
    let n = $allocator(@a) work()
    a.reset()
    printl("{kept} {n}")
}
### arena-named-function-keeps ! `work` may keep storage of the arena
$runtime_checks
let kept:array<string> = []
run = (f:(():>void)):>void => f()
note = ():>void => {kept.push("x{kept.length}")}
work = ():>int64 => {run(@note); 1}
main = () => {
    let a = Arena[]
    let n = $allocator(@a) work()
    a.reset()
    printl("{kept} {n}")
}
### arena-partial-keeps ! `work` may keep storage of the arena
$runtime_checks
let kept:array<string> = []
run = (f:((x:int64):>void)):>void => f(1)
note = (p:string x:int64):>void => {kept.push("{p}{x}")}
work = ():>int64 => {run(@note("x")); 1}
main = () => {
    let a = Arena[]
    let n = $allocator(@a) work()
    a.reset()
    printl("{kept} {n}")
}
### arena-pulls-outer-generator ! a generator made outside the expression
main = () => {
    let a = Arena[]
    let g = lazy {let s = "x"; loop i in ["a" "b" "c"] {s = "{i}{s}"; s}}
    let n = $allocator(@a) {
        let o = ""
        loop x in g {o = "{o}{x}"; if o.length >? 2 {break}}
        o
    }
    a.reset()
    loop x in g {printl("{n} {x}")}
}
### arena-gives-generator ! and a generator (generator[str]) cannot be copied yet
main = () => {
    let a = Arena[]
    let g = $allocator(@a) {
        let w = ["x"]
        lazy loop i in [0..3) {"{w[0]}{i}"}
    }
    loop x in g {printl(x)}
}
### arena-own-generators = 10 [2 4] ["b" "a"] ["a" "b"]
$runtime_checks
numbers = (n:int64):>generator<int64> => lazy loop i in [0..n) {i*i}
apply = (xs:array<int> f:((x:int):>int)):>generator<int> => lazy loop x in xs {f(x)}
main = () => {
    let a = Arena[]
    let n = $allocator(@a) {
        let s = 0
        let g = numbers(3)
        loop x in g {s += x}
        let h = lazy {let t = "k"; loop i in [0..2) {t = "{t}{i}"; t.length}}
        let k = lazy loop i in h {i}
        loop x in k {s += x}
        s
    }
    let m = $allocator(@a) [loop x in apply([1 3] (x:int):>int => x + 1) {x}]
    let sorted = $allocator(@a) {
        let xs = ["a" "b"]
        xs.sort(key=(s) => if s =? "a" {2} else {1})
        xs
    }
    let lines = $allocator(@a) {"a\nb".lines.copy()}
    a.reset()
    printl("{n} {m} {sorted} {lines}")
}
'''

# A name that starts as a part of a parameter may stand for it, uncopied; not one an unpacking
# gives a value of its own, which another part then replaces (compiler/lower_views.dewy).
PROGRAMS += r'''
### unpacked-then-part = [3 4] 7
Row:type = [xs:array<int64> name:string]
total = (row:Row):>int => {
    let [xs as v] = row
    let n = 0
    loop x in v {n += x}
    v = row.xs
    n
}
main = () => {
    let xs:array<int64> = [3 4]
    let n = total(Row[xs "a"])
    printl("{xs} {n}")
}
### unpacked-pair-then-parts = [3 4] [5]
Pair:type = [xs:array<int64> ys:array<int64>]
last = (p:Pair):>string => {
    let [v w] = [p.xs p.ys]
    loop i in [0..2) {v = p.ys; w = p.xs}
    "{w} {v}"
}
main = () => {
    let xs:array<int64> = [3 4]
    printl(last(Pair[xs [5]]))
}
### push-the-whole-into-a-part = [n=1 parts=[[n=2 parts=[[n=1 parts=[[n=2 parts=[]]]]]]]] / 1 [n=1 parts=[[n=2 parts=[]]]]
# compiler/lower_group.dewy, compiler/lower_analysis.dewy, compiler/x64_baseline.dewy: the place of a
# changed array is found after the arguments that may keep what it is part of.
Part:type = [n:int64 parts:array<Part>]
main = () => {
    let k = 1
    let p = Part[k [Part[2 []]]]
    if p.parts.length >? 0 {p.parts[0].parts.push(p)}
    printl("{p}")
    let q = Part[k [Part[2 []]]]
    if q.parts.length >? 0 {q.parts[0].parts.push(Part[q.n q.parts])}
    loop part in q.parts {loop inner in part.parts {printl("{part.parts.length} {inner}")}}
}
### push-a-value-that-keeps-the-whole = [[1 2]] [[1 2 3]] / [[1 0]] [[1 0 7]] / [[true false]] [[true false true]]
let table:array<array<int64>> = [[1 0]]
let seen:array<array<int64>> = []
note = ():>int64 => {seen = table; 7}
add = (@xs:array<int64> n:int64):>void => {xs.push(n)}
main = () => {
    let xs:array<array<int64>> = [[1 2]]
    let keep:array<array<int64>> = []
    xs[0].push({keep = xs; 3})
    printl("{keep} {xs}")
    if table.length >? 0 {add(@table[0] note())}
    printl("{seen} {table}")
    let bits:array<array<bool>> = [[true false]]
    let kept:array<array<bool>> = []
    bits[0].push({kept = bits; true})
    printl("{kept} {bits}")
}
### resize-by-a-value-that-keeps-the-whole = [[1 0]] [[1 0 5]] / [[1 0]] [[1]] / [[true false]] [[true true]]
main = () => {
    let xs:array<array<int64>> = [[1 0]]
    let keep:array<array<int64>> = []
    xs[0].insert({keep = xs; 5} 2)
    printl("{keep} {xs}")
    let ys:array<array<int64>> = [[1 0]]
    ys[0].truncate({keep = ys; 1})
    printl("{keep} {ys}")
    let bits:array<array<bool>> = [[true false]]
    let kept:array<array<bool>> = []
    bits[0][..] = {kept = bits; true}
    printl("{kept} {bits}")
}
### mutable-argument-before-a-copy = [6 0] [1 0] / [[1] [2 9]] 0
bump = (@x:int64 n:int64):>void => {x += n}
main = () => {
    let xs:array<int64> = [1 0]
    let keep:array<int64> = []
    bump(@xs[0] {keep = xs; 5})
    printl("{xs} {keep}")
    let rows:array<array<int64>> = [[1] [2]]
    let i = 1
    rows[i].push({i = 0; 9})
    printl("{rows} {i}")
}
### give-a-part-the-whole = [[n=1 ks=[[n=1 ks=[]]]]] / [[n=1 ks=[[n=1 ks=[]]]]]
# compiler/lower_group.dewy: the array read is the one from before the place got storage of its own.
Row:type = [n:int64 ks:array<Row>]
main = () => {
    let k = 1
    let rows:array<Row> = [Row[k []]]
    rows[0].ks = rows
    printl("{rows}")
    let more:array<Row> = []
    more.push(Row[k more])
    if more.length >? 0 {more[0].ks.extend(more)}
    printl("{more}")
}
### match-of-nothing-as-a-value ! match arm has no value
# compiler/checks_match_hooks.dewy, compiler/checker_match.dewy: every arm gives nothing, and the
# function gives back a number.
count = (n:int64?):>int64 => {
    match n {
        <none> => {printl("none")}
        m:int64 => {printl("{m}")}
    }
}
main = () => {printl("{count(none)}")}
### match-of-nothing-as-nothing = odd / fine / odd / fine / odd / it
Odd:type = type of error & [why:string]
first = (n:int64?):>void|Odd => {
    match n {
        <none> => {printl("odd")}
        m:int64 => {Odd["{m}"]}
    }
}
last = (n:int64?):>Odd|void => {
    match n {
        m:int64 => {Odd["it"]}
        <none> => {printl("odd")}
    }
}
told = (r:void|Odd) => {match r {e:Odd => {printl(e.why)} _ => {printl("fine")}}}
main = () => {
    told(first(none))
    let r = last(none)
    match r {e:Odd => {printl(e.why)} _ => {printl("fine")}}
    let q = last(3)
    match q {e:Odd => {printl("odd"); printl(e.why)} _ => {printl("fine")}}
}
### a-body-lowered-twice = 6 0 / 2 0
# compiler/lower_group.dewy: a fused generator's loop body and a deferred block are lowered at each
# value and exit; a copy that is a view in one of them is released in the others.
from p"@lib/core/rt.jo" import alloc_count
Pair:type = [xs:array<int64> name:string]
let k:int64 = 1
let n:int64 = 0
pulled = ():>void => {
    let pair = Pair[[4 k] "a{k}"]
    let gen = lazy {1 2 3}
    n = 0
    loop y in gen {let kept = pair; n += kept.name.length}
}
deferred = (stop:bool):>void => {
    let pair = Pair[[4 k] "a{k}"]
    n = 0
    defer {let kept = pair; n += kept.xs.length}
    if stop {return}
}
main = () => {
    pulled()
    deferred(true)
    let before = alloc_count()
    pulled()
    pulled()
    let made = alloc_count() - before
    printl("{n} {made}")
    let later = alloc_count()
    deferred(true)
    deferred(false)
    let more = alloc_count() - later
    printl("{n} {more}")
}
'''

# A value with a `$__drop__` hook: `count` prints the blocks and the values a function leaves
# behind, both 0 when each is given back once.
OWNER = r'''
from p"@lib/core/rt.jo" import alloc_count
let k:int64 = 1
let made:int64 = 0
let gone:int64 = 0
O:type = type of [id:int64
    $__drop__ = ():>void => {gone += 1}
    $__copy__ = ():>O => {made += 1 return O[id]}
]
mk = (n:int64):>O => {made += 1; O[n]}
main = () => {
    run()
    let before = alloc_count()
    run()
    printl("{alloc_count() - before} {made - gone}")
}
'''
# A string or an `int` beside an owner in a record is given back too (compiler/lower_helpers.dewy).
PROGRAMS += (r'''
### beside-owner = s1 9223372036854775808 u1 / s1 9223372036854775808 u1 / 0 0
P:type = [a:O s:string n:int t:string?]
run = ():>void => {
    let p = P[mk(1) "s{k}" 9223372036854775807 + k "u{k}"]
    let q = p.copy()
    q.s = "x{k}"
    printl("{p.s} {q.n} {p.t}")
}
### beside-owner-tuple = t1 / t1 / 0 0
run = ():>void => {
    let pair:[O string] = [mk(2) "t{k}"]
    printl("{pair[1]}")
}
''').replace('run = ', OWNER + 'run = ')

# `[a b] = [b a]` exchanges two owners, each still dropped once (compiler/lower_group.dewy); a
# target that may not be replaced is refused as in `a = b` (compiler/ownership_checks.dewy).
PROGRAMS += (r'''
### exchange-owners = 2 1 / 2 1 / 0 0
run = ():>void => {
    let a = mk(1)
    let b = mk(2)
    [a b] = [b a]
    printl("{a.id} {b.id}")
}
### exchange-in-a-loop = 2 1 4 / 2 1 4 / 0 0
run = ():>void => {
    let a = mk(1)
    let b = mk(2)
    let n:int64 = 0
    loop i in [0..5) {[a n b] = [b i a]}
    [_ n] = [mk(3) n]
    printl("{a.id} {b.id} {n}")
}
### exchange-lent-owner ! cannot replace a borrowed owner
other = (@a:O b:O):>void => {[a b] = [b a]}
run = ():>void => {
    let a = mk(1)
    other(@a mk(2))
}
''').replace('run = ', OWNER + 'run = ')

# An owner moved out of a local a generator uses between two yields, or out of a part of one its
# frame holds, is dropped where it went (compiler/copy_ops.dewy).
PROGRAMS += (r'''
### generator-moves-owner = 1 / 9 / 1 / 9 / 0 0
run = ():>void => {
    let j = k
    let g = lazy {{let w = mk(j); let z = [w mk(4)]; z[0]} mk(9)}
    loop y in g {printl("{y.id}")}
}
### generator-moves-part = 1 / 5 / 1 / 5 / 0 0
run = ():>void => {
    let j = k
    let g = lazy {{let w:O|string = mk(j); match w {m:O => m _ => mk(8)}} mk(5)}
    loop y in g {printl("{y.id}")}
}
### generator-matches-owner = 1 / 1 / 0 0
run = ():>void => {
    let v:O? = mk(1)
    let g = lazy {(match v {m:O => {m} _ => {mk(3)}})}
    loop y in g {printl("{y.id}")}
}
### generator-left-early = 0 / 0 / 0 0
run = ():>void => {
    let g = lazy {loop i in [0..2) {{let w = mk(i); [w][0]}} mk(7)}
    loop y in g {printl("{y.id}"); break}
}
''').replace('run = ', OWNER + 'run = ')

# A type test of a member read through an optional receiver ends (compiler/checker_type_tests.dewy).
PROGRAMS += r'''
### test-through-optional = false false false false / true false true false / false true false true
R:type = [w:'a'|'b'|none u:string|int64 v:int64?]
show = (r:R?):>void => {printl("{r.w is? 'a'} {r.u is? string} {r.u is? 1} {r.v is? 2}")}
main = () => {
    show(none)
    show(R['a' 1 none])
    show(R['b' "x" 2])
}
'''

# The value `a ?? b` takes from an owning `a` or `b` is cleaned up once (compiler/lower_group.dewy).
PROGRAMS += (r'''
### coalesce-owner = 5 3 / 5 3 / 0 0
pick = (a:O? n:int64):>O => a ?? mk(n)
run = ():>void => {
    let keep = mk(3)
    let g = lazy {{let b:O? = mk(4); b ?? mk(5)}}
    loop y in g {}
    printl("{pick(none 5).id} {keep.id}")
    let after = lazy {keep}
}
''').replace('run = ', OWNER + 'run = ')

# A value waiting in a call or a literal is dropped when a later part of it leaves early
# (compiler/lower_group.dewy, compiler/lower_storage.dewy).
PROGRAMS += (r'''
### early-exit-drops-arguments = 0 0
Er:type = type of error & [m:string]
bad = (n:int64):>int64|Er => {if k =? 1 {return Er["x{k}"]} n}
badO = (n:int64):>O|Er => {if k =? 1 {return Er["x{k}"]} mk(n)}
two = (a:O _n:int64):>O => a
call = ():>O|Er => {two(mk(1) bad(2) or_throw)}
nested = ():>array<O>|Er => {[mk(1) two(mk(3) bad(2) or_throw)]}
pair = ():>[O string O]|Er => {[mk(1) "s{k}" badO(2) or_throw]}
returns = ():>O => {two(mk(1) (if k =? 1 {return mk(9)} else {4}))}
run = ():>void => {
    call();
    nested();
    pair();
    returns();
    loop i in [0..3) {let x = two(mk(1) (if i =? 1 {break} else {4})) if x.id =? 0 {printl("none")}}
}
### early-exit-before-an-entry-is-written-back = ["a1" "b" "z1" "c1" "z1"] [] / ["a1" "b" "z1" "c1" "z1"] [] / ["a1" "b" "z1" "c1" "z1"] [] / 0
from p"@lib/core/rt.jo" import alloc_count
Er:type = type of error & [m:string]
S:type = [count:int64=0 log:array<string>=[]]
M:type = [name:string run:((@s:S word:string):>int64)]
Host:type = [peers:dict<int64 S>=[]]
let k:int64 = 1
bump = (@s:S word:string):>int64 => {
    s.log.push(word.lower)
    return s.log.length
}
table = ():>array<M> => [M["a" @bump]]
feed = (words:array<string> @s:S lim:int64):>int => {
    words.push("Z{lim}")
    let total:int = 0
    loop m in table() {loop w in words {total += m.run(@s w)}}
    return total
}
bad = (n:int64 lim:int64):>int64|Er => if n >? lim {Er["x"]} else {n}
poll = (@h:Host j:int64 words:array<string> lim:int64):>int|Er => {
    if j in? h.peers {return feed(words @h.peers[j] bad(j lim) or_throw)}
    return 0
}
go = ():>void => {
    let h = Host()
    h.peers[1] = S()
    h.peers[2] = S()
    poll(@h 2 ["A{k}" "B"] 1);
    poll(@h 1 ["A{k}" "B"] 1);
    poll(@h 1 ["C{k}"] 1);
    printl("{(h.peers.get(1) ?? S()).log} {(h.peers.get(2) ?? S()).log}")
}
main = () => {
    go();
    let before = alloc_count()
    go();
    go();
    printl("{alloc_count() - before}")
}
### early-exit-drops-generator = 0
from p"@lib/core/rt.jo" import alloc_count
Er:type = type of error & [m:string]
let k:int64 = 1
bad = (n:int64):>int64|Er => {if k =? 1 {return Er["x{k}"]} n}
sum = (g:generator<string> n:int64):>int64 => {let t = n loop s in g {t += s.length} t}
go = ():>int64|Er => {
    let s = "s{k}"
    sum((lazy {s "b{s}"}) bad(3) or_throw)
}
main = () => {
    go();
    let before = alloc_count()
    go();
    go();
    printl("{alloc_count() - before}")
}
### early-exit-drops-copies = 0
from p"@lib/core/rt.jo" import alloc_count
$explicit_copies
Er:type = type of error & [m:string]
let k:int64 = 1
bad = (n:int64):>int64|Er => {if k =? 1 {return Er["x{k}"]} n}
keep = (xs:array<string> n:int64):>array<string> => {xs.push("{n}") return xs}
go = ():>int64|Er => {
    let xs = ["a{k}"]
    keep(xs bad(3) or_throw).length
}
main = () => {
    go();
    let before = alloc_count()
    go();
    go();
    printl("{alloc_count() - before}")
}
''').replace('run = ', OWNER + 'run = ')

# Pushes in a row are done together only when none of their values leaves or writes first
# (compiler/lower_group.dewy).
PROGRAMS += r'''
### pushes-with-an-exit = [1] [1 1 2] [2 5]
main = () => {
    let k:int64 = 1
    let xs:array<int64> = []
    loop _ in [0..3) {xs.push(1) xs.push(if k =? 1 {break} else {2})}
    let ys:array<int64> = []
    loop i in [0..2) {ys.push(1) ys.push(if i =? 0 {continue} else {2})}
    let zs:array<int64> = []
    let n:int64 = 2
    zs.push(n)
    zs.push(if k =? 1 {n = 5; n} else {3})
    printl("{xs} {ys} {zs}")
}
'''

# A value is moved only when no way on reads it: an arm, or the right of `and`, `or` and `??`,
# that writes or leaves runs on some of them (compiler/copy_ops.dewy).
PROGRAMS += (r'''
### move-past-a-branch = 2 2 2 2 2 / 2 2 2 2 2 / 0 0
$runtime_checks
drain = (v:array<O>):>O? => {let q = v; if q.length >? 0 {return q.pop()} none}
use = (v:array<O>):>int64 => {let q = v; if q.length >? 0 {q[0] = mk(7)} 1}
arm_writes = (v0:array<O>):>int64 => {let v = v0.copy(); match k {1 => {use(v);} 2 => {v = [mk(3)]} _ => {}} v.length}
arm_leaves = (v0:array<O>):>int64 => {let v = v0.copy(); match k {1 => {use(v);} _ => {return 0}} v.length}
otherwise = (v0:array<O>):>int64 => {let v = v0.copy(); let o = drain(v) ?? {return 0}; v.length}
either = (v0:array<O>):>int64 => {let v = v0.copy(); if use(v) =? 1 or {v = []; true} {} v.length}
both = (v0:array<O>):>int64 => {let v = v0.copy(); if use(v) =? 2 and {v = []; true} {} v.length}
run = ():>void => {
    let v = [mk(1) mk(2)]
    printl("{arm_writes(v)} {arm_leaves(v)} {otherwise(v)} {either(v)} {both(v)}")
}
### move-past-a-branch-explicit ! implicit costly copy of W
$explicit_copies
W:type = [s:string xs:array<int64>]
use = (w:W):>int64 => {let q = w; q.s = "z"; 3}
main = () => {
    let k:int64 = 1
    let w = W["x{k}" [1]]
    match k {1 => {use(w);} _ => {return}}
    printl(w.s)
}
''').replace('run = ', OWNER + 'run = ')

# The place an expression reads or writes last is still its variable's while the index, the
# right side or the argument beside it is evaluated (compiler/copy_ops.dewy).
PROGRAMS += (r'''
### move-beside-a-place = 1 / 2 / 3 4 / 1 / 2 / 3 4 / 0 0
$runtime_checks
take = (v:array<O>):>O => {let q = v; if q.length >? 0 {return q.pop()} mk(9)}
one = (v:array<O>):>int64 => {let q = v; if q.length >? 0 {q[0] = mk(7)} 1}
W:type = [a:O b:array<O>]
second = (w:W):>O => {let q = w; q.a}
run = ():>void => {
    let a = [mk(1) mk(2)]
    a[0] = take(a)
    let b = [mk(1) mk(2)]
    printl("{b[one(b) - 1].id}")
    let c = [mk(1) mk(2)]
    c.push(take(c))
    let d = [mk(1) mk(2)]
    d.extend(d)
    let e = W[mk(1) [mk(3)]]
    e.b.push(second(e))
    let f = [mk(1) mk(2)]
    printl("{f[one(f)].id}")
    let g = [mk(1) mk(2)]
    g.reserve(one(g))
    let h = [mk(1) mk(2)]
    let m = [mk(1) mk(2)]
    h.extend(h)
    m.push(take(m))
    printl("{m.length} {h.length}")
}
### move-beside-an-index ! implicit costly copy of array<string>
$explicit_copies
$runtime_checks
set = (v:array<string>):>int64 => {let q = v; if q.length >? 0 {q[0] = "z"} 1}
main = () => {
    let k:int64 = 1
    let v = ["a{k}" "b{k}"]
    printl(v[set(v)])
}
''').replace('run = ', OWNER + 'run = ')

# The name a loop gives an element reads the array it is in (compiler/copy_ops.dewy).
PROGRAMS += (r'''
### move-under-an-element = 1 / 5 / 6 / 1 / 5 / 6 / 0 0
$runtime_checks
use = (v:array<O>):>int64 => {let q = v; if q.length >? 0 {q[0] = mk(7)} 1}
run = ():>void => {
    let v = [mk(1) mk(2)]
    loop x in v {use(v); printl("{x.id}"); break}
    let d = [1 -> mk(4) 2 -> mk(8)]
    loop [a b] in d {let u = d; printl("{a + b.id}"); break}
    let w:array<O?> = [mk(6) none]
    loop x in w {if x isnt? none {let u = w; printl("{x.id}"); break}}
}
### move-under-an-element-explicit ! implicit costly copy of array<string>
$explicit_copies
$runtime_checks
set = (v:array<string>):>int64 => {let q = v; if q.length >? 0 {q[0] = "z{q.length}"} 1}
main = () => {
    let k:int64 = 1
    let v = ["a{k}" "b{k}"]
    loop x in v {let u = set(v) printl(x) break}
}
''').replace('run = ', OWNER + 'run = ')

# A key in a map literal is the one it had when read, whatever its value then does
# (compiler/lower_group.dewy, compiler/x64_baseline.dewy).
PROGRAMS += r'''
### key-before-value = x1 z1 / w1 / 1 / y1 5 / 4 2 / x1 / m1 1 / m1 1
$runtime_checks
R:type = [s:string n:int64]
P:type = [x:int64 y:int64]
change = (@s:string):>string => {s = "q"; "c"}
main = () => {
    let k:int64 = 1
    let s = "x{k}"
    let a = [s -> {s = "q{k}"; "z{k}"}]
    loop [key value] in a {printl("{key} {value}")}
    let v = ["w{k}"]
    let b = [v[0] -> {v = ["q{k}"]; "z{k}"}]
    loop [key _] in b {printl(key)}
    let j = k
    let c = [j -> {j = 5; "z{k}"}]
    loop [key _] in c {printl("{key}")}
    let r = R["y{k}" 5]
    let d = [r -> {r = R["q{k}" 6]; 1}]
    loop [key _] in d {printl("{key.s} {key.n}")}
    let p = P[4 2]
    let e = [p -> {p = P[5 6]; 1}]
    loop [key _] in e {printl("{key.x} {key.y}")}
    let t = "x{k}"
    let f = [t -> change(@t)]
    loop [key _] in f {printl(key)}
    let m = ["m{k}"]
    let g = [m -> {m[0] = "q{k}"; 1}]
    loop [key value] in g {printl("{key.get(0) ?? ""} {value}")}
    let n = ["m{k}"]
    let h = [n.get(0) ?? "" -> {n = []; 1}]
    loop [key value] in h {printl("{key} {value}")}
}
'''

# `within` gives back what its task group used (lib/std/tasks.jo).
PROGRAMS += r'''
### within-leaves-nothing = 0
from p"@lib/core/rt.jo" import alloc_count
slow = (s:string):>string|Canceled => {sleep(20ms) or_throw "s{s}"}
quick = (s:string):>string|Canceled => "f{s}"
main = () => {
    let k:int64 = 1
    within(1ms @slow("a{k}"));
    let before = alloc_count()
    within(1ms @slow("a{k}"));
    within(1s @quick("a{k}"));
    printl("{alloc_count() - before}")
}
'''

# A generator gives a part of a record it made, whose type holds a closure: the record's last use
# moves the part out (compiler/copy_ops.dewy).
PROGRAMS += r'''
### generator-gives-a-part = c1 ["m1"] / c1 ["m1"] / 0
$explicit_copies
from p"@lib/core/rt.jo" import alloc_count
Part:type = [call:(():>string) more:array<string>]
Whole:type = [name:string part:Part]
run = (k:int64):>void => {
    let g = lazy {
        let whole = Whole["n" Part[(() => "c{k}") ["m{k}"]]]
        whole.part
    }
    loop p in g {printl("{p.call()} {p.more}")}
}
main = () => {
    run(1)
    let before = alloc_count()
    run(1)
    printl("{alloc_count() - before}")
}
'''

# An array of closures passed to a call is kept for it, a copy `$explicit_copies` asks for: the
# default build used to empty the variable instead (compiler/x64_baseline.dewy).
PROGRAMS += r'''
### closures-passed ! implicit costly copy of array<(():>string)>
$explicit_copies
show = (a:array<(():>string)>):>int64 => {
    let v = a.reversed
    printl(a.length)
    v.length
}
main = () => {
    let k:int64 = 1
    let xs:array<(():>string)> = [() => "a{k}"]
    printl(show(xs))
}
'''

# A narrowed name stands for the owner it narrows: one a loop reads each turn is not moved in it
# (compiler/copy_ops.dewy).
PROGRAMS += (r'''
### move-of-a-narrowed-owner = 1 1 / 1 1 / 1 1 / 1 1 / 0 0
use = (o:O):>int64 => {let q = o; q.id}
run = ():>void => {
    let v:O? = mk(1)
    if v is? none {return}
    let w:O|string|int64 = mk(2)
    if w is? string {return}
    loop i in [0..2) {match w {m:O => {} _ => {}}}
    loop i in [0..2) {printl("{use(v)} {v.id}")}
    loop i in [0..2) {let f = ():>int64 => use(v); if f() not=? 1 {printl("bad")}}
}
''').replace('run = ', OWNER + 'run = ')

# compiler/checker_indexes.dewy: a slice of a fixed packed array keeps its storage.
PROGRAMS += r'''
### packed-fixed-slice = [true true false false true false true] [true true false false true false true] [true true false false true false true] 4 t t f f t f t
$runtime_checks
let k = 1
main = () => {
    let f:array<bool length=20 packed=uint8> = [true true true true false false true false true false false false true true false true false false true false]
    let s = f[k*2..k*9)
    let t:array<bool> = f[k*2..k*9)
    let u:array<bool packed=uint16 bit_order='msb_first'> = f[k*2..k*9)
    print("{s} {t} {u} {f[k*2..k*9).count(true)}")
    loop x in f[k*2..k*9) {print(if x {" t"} else {" f"})}
    printl("")
}
'''

# lib/core/rt.jo: a packed array grown into spare room starts each word cleared.
PROGRAMS += r'''
### packed-growth-in-used-memory = 0 0 0 0 0 0
$runtime_checks
let k = 1
dirty = ():>void => {
    let xs:array<int64> = [loop i in [0..40) -1-i]
    if xs[k] >? 0 {printl("no")}
}
run = (n:int64):>array<int64> => {
    dirty()
    let f:array<bool length=9> = fill(false 9)
    let a:array<bool packed=uint8> = f
    loop _ in [0..n) {a.push(false)}
    dirty()
    let b:array<bool packed=uint8> = not (not a)
    b.resize(n+80)
    dirty()
    let c = a[k..9)
    loop _ in [0..n) {c.insert(false c.length)}
    [a.count(true) b.count(true) c.count(true)]
}
main = () => {
    let [a b c] = run(100)
    let [d e f] = run(30)
    printl("{a} {b} {c} {d} {e} {f}")
}
'''

# A part of a packed grid read as a plain array, and written into a grid stored another way, keeps
# its elements (compiler/coerce_expression.dewy, lib/std/nd.jo).
PROGRAMS += r'''
### packed-grid-part-elsewhere = [true false true true true true] [true false true true true true] / 4 false / 18 false / [false false true false true true true true]
$runtime_checks
let k = 1
main = () => {
    let bytes:array<bool length=[2 8] packed=uint8> = fill(true 2 8)
    bytes[0 k*3] = false
    let plain:array<bool> = bytes[0 [2..7]]
    let words:array<bool packed=uint64 bit_order='msb_first'> = bytes[0 [2..7]]
    printl("{plain} {words}")
    let grid:array<bool length=[2 8]> = fill(false 2 8)
    grid[[0..1] [2..4]] = bytes[[0..1] [2..4]]
    grid[0 [2..4]] = bytes[0 [2..4]]
    grid[1 [2..4]] = plain[0..3)
    printl("{grid.count(true)} {grid[1 3]}")
    let wide:array<bool length=[2 10] packed=uint16> = fill(true 2 10)
    wide[[0..1] [0..7]] = bytes[[0..1] [0..7]]
    wide[1 [0..2]] = grid[1 [2..4]]
    printl("{wide.count(true)} {wide[1 1]}")
    bytes[[0..1] [0 1]] = grid[[0..1] [0 1]]
    printl("{row(bytes 0)}")
}
'''

# The optimizer drops a value's retain and release that cancel out, not the release after them
# (compiler/opt_cleanup.dewy).
PROGRAMS += r'''
### unused-copy-of-a-generated-value = 0 0
from p"@lib/core/rt.jo" import alloc_count
let k:int64 = 1
run = ():>int => {
    let g = lazy {"s{k}"}
    let h = lazy {[k 2]}
    let n = 0
    loop y in g {y = y.copy}
    loop y in g {n += 1}
    loop y in h {let z = y let w = z}
    loop y in h {n += 1}
    n
}
main = () => {
    let n = run()
    let before = alloc_count()
    run();
    let after = alloc_count() - before
    printl("{n} {after}")
}
'''

# A made text read as its bytes is dropped with them (compiler/lower_group.dewy, to_bytes).
PROGRAMS += r'''
### bytes-of-a-made-text = 0 [97 49] 4
from p"@lib/core/rt.jo" import alloc_count
let k:int64 = 1
total = (xs:array<uint8>):>int64 => xs.length
run = ():>string => {
    let b = "a{k}" as array<uint8>
    let s = "b{k}"
    let c = s as array<uint8>
    c.push(uint8(3))
    let n = total("{s}{k}" as array<uint8>) + ("{k}".upper as array<uint8>).length
    "{b} {n}"
}
main = () => {
    run();
    let before = alloc_count()
    run();
    let after = alloc_count() - before
    printl("{after} {run()}")
}
'''

# A growable array and a fixed one of another length are unequal, as two fixed ones are
# (compiler/binary_operator_checks.dewy, compiler/lower_group.dewy, compiler/x64_baseline.dewy).
PROGRAMS += r'''
### growable-and-fixed-compare = false true false false true false / true false false / true false false true false false / true false false / true false false / true false / true true false true / false false / true false / true / true 10 / false false true false true true false
R:type = [n:string k:int]
let calls = 0
f = (a:array<int> b:array<int length=2>) => a =? b
f2 = (a:array<int> b:array<int length=2>) => b not=? a
fs = (a:array<string> b:array<string length=2>) => a =? b
f64 = (a:array<int64> b:array<int length=2>) => a =? b
g64 = (a:array<int> b:array<int64 length=2>) => b =? a
fb = (a:array<uint8> b:array<uint8 length=3>) => a =? b
fr = (a:array<R> b:array<R length=1>) => a =? b
fn = (a:array<array<int>> b:array<array<int> length=2>) => a =? b
fp = (a:array<bool packed=uint8> b:array<bool packed=uint8 length=3>) => a =? b
fq = (a:array<bool> b:array<bool packed=uint8 length=3>) => a =? b
fq2 = (a:array<bool packed=uint8> b:array<bool length=3>) => b =? a
ff = (a:array<float64> b:array<float64 length=2>) => a =? b
mk = ():>array<int> => {calls += 1  [1 2]}
mf = ():>array<int length=2> => {calls = calls * 10  [1 2]}
main = () => {
  let k = 1
  let xs = [1 2 3]
  printl"{f(xs [1 2])} {f([k 2] [1 2])} {f([k 3] [1 2])} {f([] [1 2])} {f2(xs [1 2])} {f2([k 2] [1 2])}"
  printl"{fs(["a{k}" "b"] ["a1" "b"])} {fs(["a{k}"] ["a1" "b"])} {fs(["a{k}" "c"] ["a1" "b"])}"
  printl"{f64([1 2] [1 2])} {f64([1 2 3] [1 2])} {f64([1 5] [1 2])} {g64([1 2] [1 2])} {g64([10^30 2] [1 2])} {g64([] [1 2])}"
  printl"{fb("abc" as array<uint8> [97 98 99])} {fb("ab{k}" as array<uint8> [97 98 99])} {fb("abcd" as array<uint8> [97 98 99])}"
  printl"{fr([R["x{k}" 2]] [R["x1" 2]])} {fr([R["x{k}" 2] R["" 1]] [R["x1" 2]])} {fr([R["x{k}" 3]] [R["x1" 2]])}"
  printl"{fn([[1] [2 k]] [[1] [2 1]])} {fn([[1]] [[1] [2 1]])}"
  let bs:array<bool packed=uint8> = [true false true]
  printl"{fp(bs [true false true])} {fq([true false true] [true false true])} {fq([true false] [true false true])} {fq2(bs [true false true])}"
  bs.push(false)
  printl"{fp(bs [true false true])} {fq2(bs [true false true])}"
  bs.pop;
  printl"{fp(bs [true false true])} {fq2(bs [true false false])}"
  printl"{ff([1.0 0.0] [1.0 (-0.0)])}"
  printl"{mk() =? mf()} {calls}"
  let ys = [1 2 3]
  let two:array<int length=2> = [1 2]
  printl"{ys =? two} {[1 2 3] =? two} {[k 2] =? two} {two =? [1 2 3]} {ys[0..1] =? two} {two =? ys[0..1]} {ys[0..] =? two}"
  if ys =? two {printl"{ys.length}"}
}
'''

# The same in a constant, under an element's own equality and for a secret.
PROGRAMS += r'''
### growable-and-fixed-compare-constants = false true 5 / true / true false
const a:array<int> = [1 2 3]
const b:array<int length=2> = [1 2]
const c = a =? b
const d = a[0..1] =? b
$assert not c
h = (xs:array<int> t:array<int length=2>) => {
  if xs =? t {return xs[1]}
  0
}
Er:type=type of error & [m:string]
R:type=[k:int w:float64  __eq__=(o:R):>bool=>k =? o.k]
q = (x:array<R> y:array<R length=2>) => x =? y
s = (x:secret<array<uint8>> y:array<uint8 length=4>) => x =? y
main=()=>{printl"{c} {d} {h([1 5] [1 5])}"
 printl"{s("abcd" as array<uint8> [97 98 99 100])}"
 printl"{q([R[1 2.0] R[2 3.0]] [R[1 5.0] R[2 6.0]])} {q([R[1 2.0] R[2 3.0]] [R[1 5.0] R[3 6.0]])}"
}
'''

# swap and reverse move owners, without a copy or a hook (lib/core/array.jo,
# compiler/checks_thin.dewy).
PROGRAMS += r'''
### swap-and-reverse-of-owners = 1 / 2 / 3 / 3 / 1 / 2 / 2 5 / 1 4 / 3 6 / [[n="a1" ks=[1]] [n="b1" ks=[1 2]] [n="c1" ks=[9]]] [[n="a1" ks=[1]] [n="b1" ks=[1 2]] [n="c1" ks=[]]] [n="a1" ks=[1]] / [[n="b1" ks=[1 2]] [n="a1" ks=[1]] [n="c1" ks=[9]]] [[n="a1" ks=[1]] [n="b1" ks=[1 2]] [n="c1" ks=[9]]] / none / 2 / 1 / 1 / 2 / 3 / 3 / 1 / 2 / 2 5 / 1 4 / 3 6 / [[n="a1" ks=[1]] [n="b1" ks=[1 2]] [n="c1" ks=[9]]] [[n="a1" ks=[1]] [n="b1" ks=[1 2]] [n="c1" ks=[]]] [n="a1" ks=[1]] / [[n="b1" ks=[1 2]] [n="a1" ks=[1]] [n="c1" ks=[9]]] [[n="a1" ks=[1]] [n="b1" ks=[1 2]] [n="c1" ks=[9]]] / none / 2 / 1 / 0 0 22
$runtime_checks
from p"@lib/core/rt.jo" import alloc_count
let k:int64 = 1
let made:int64 = 0
let gone:int64 = 0
O:type = type of [id:int64
    $__drop__ = ():>void => {gone += 1}
    $__copy__ = ():>O => {made += 1 return O[id]}
]
mk = (n:int64):>O => {made += 1; O[n]}
R:type = [n:int64 o:O]
Q:type = [n:string ks:array<int>]
E:type = 'none' | 'some'
let gq:array<Q> = []
run=():>void=>{
  let xs=[mk(3) mk(1) mk(2)]  let zs=xs.copy
  xs.reverse  xs.swap(0 1)
  loop x in xs {printl"{x.id}"}
  loop x in zs {printl"{x.id}"}
  let rs=[R[1 mk(4)] R[2 mk(5)] R[3 mk(6)]]
  rs.swap(0 2) rs.reverse rs.swap(1 0)
  loop r in rs {printl"{r.n} {r.o.id}"}
  let qs=[Q["a{k}" [k]] Q["b{k}" [k 2]] Q["c{k}" []]]  let ps=qs  let first=qs[0]
  qs.swap(0 2) qs[0].ks.push(9)  qs.reverse
  printl"{qs} {ps} {first}"
  gq = qs  gq.swap(0 1)  printl"{gq} {qs}"
  let os:array<O?> = [mk(1) none mk(2)]  os.reverse  os.swap(0 1)  let l = os.length  loop o in os {if o isnt? none {printl"{o.id}"} else {printl"none"}}
}
main=()=>{run() let b=alloc_count() run() printl"{alloc_count()-b} {made-gone} {made}"}
### swap-of-move-only-owners = 2 3 1 / 0
$runtime_checks
let gone:int64 = 0
O:type = type of [id:int64
    $__drop__ = ():>void => {gone += 1}
]
main = () => {
    if gone =? 0 {
        let xs = [O[1] O[2] O[3]]
        xs.reverse()
        xs.swap(0 1)
        printl("{xs[0].id} {xs[1].id} {xs[2].id}")
    }
    printl("{gone - 3}")
}
'''

# compiler/copy_ops.dewy: a parameter holding a function is a value of its own (a call may change the
# function's state), so the caller hands it over at its last use or writes a copy.
PROGRAMS += r'''
### explicit-copies-closure-parameter = 12 / 6 / 8 / 24 / 11 / 25 / 12 / 27 / 8 / 9 / 6 6 / 28 28
$explicit_copies
ap = (f:((x:int64):>int) n:int64):>int => f(n) + f(n)
twice = (f:((x:int64):>int) n:int64):>int => ap((@f).copy n) + ap(@f n)
Op:type = [f:((x:int64):>int) k:int64]
run = (o:Op n:int64):>int => (o.f)(n) + o.k
opt = (f:((x:int64):>int)|none n:int64):>int => {
  if f is? none { return 0 }
  f(n)
}
pick = (b:bool f:((x:int64):>int) g:((x:int64):>int) n:int64):>int => if b {f(n)} else {g(n)}
klass = (n:int64 f:((x:int64):>int)):>int => { let t:int = 0  loop i in [0..n) { t += f(i) } t }
main = () => {
  let k = [1 2 3]
  let n = k.length
  let g = (x:int64):>int => x + n
  printl"{ap((@g).copy 3)}"
  loop i in [0..2) { printl"{ap((@g).copy i)}" }
  printl"{twice(@g 3)}"
  let c = 0
  let h = ($capture c x:int64):>int => { c += 1  x * 10 + c }
  printl"{h(1)}"
  printl"{ap((@h).copy 1)}"
  printl"{h(1)}"
  printl"{ap(@h 1)}"
  printl"{ap((x:int64):>int => x + 1 3)}"
  let g1 = ($capture n x:int64):>int => { n += 1  x + n }
  let o = Op[@g1 3]
  printl"{run(o 2)}"
  let g2 = ($capture n x:int64):>int => { n += 1  x + n }
  printl"{pick(true (@g2).copy (@g2).copy 2)} {pick(false (@g2).copy @g2 2)}"
  let g3 = ($capture n x:int64):>int => { n += 1  x + n }
  printl"{klass(4 (@g3).copy)} {klass(4 (@g3).copy)}"
}
### explicit-copies-closure-parameter-twice ! implicit costly copy of (x:int64:>int)
$explicit_copies
ap = (f:((x:int64):>int) n:int64):>int => f(n) + f(n)
main = () => {
  let n = [1 2 3].length
  let g = (x:int64):>int => x + n
  printl"{ap(@g 3)}{ap(@g 3)}"
}
'''

# compiler/facts_forks.dewy: a parallel range's positions are below the captured length (or name) its
# end is; not below another array's, nor below a length that changed since.
PROGRAMS += r'''
### parallel-over-a-length = [1 2 3] [8 10] / [1 4 9 49 64] [1 2 3 7 8] / [1 1 4 1] [1 2 3 7 8] / [1 2 3 7 8] / [2 3 4 8] / [3 4 5]
doubled = (xs:array<int64>) => [parallel i in [0..xs.length) xs[i] * 2]
main = () => {
  let lit = [1 2 3]
  printl"{[parallel i in [0..lit.length) lit[i]]} {doubled([4 5])}"
  let xs = [1 2 3 7]
  xs.push(8)
  let same = xs
  let n = xs.length
  printl"{[parallel i in [0..xs.length) xs[i] * same[i]]} {[parallel i in [0..n) xs[i]]}"
  printl"{[parallel i in [1..xs.length) xs[i] - xs[i-1]]} {[parallel i in [0..xs.length-1] xs[i]]}"
  loop k in [0..3) {
    printl"{[parallel i in [0..xs.length) xs[i] + k]}"
    if xs.length >? 0 { xs.pop(); }
  }
}
### parallel-past-a-length ! cannot prove index is in bounds: `xs[i]` needs `xs.length >? i`
main = () => {
  let xs = [1 2 3]
  printl"{[parallel i in [0..xs.length] xs[i]]}"
}
### parallel-over-another-length ! cannot prove index is in bounds: `xs[i]` needs `xs.length >? i`
main = () => {
  let xs = [1 2]
  let ys = [1 2 3]
  printl"{[parallel i in [0..ys.length) xs[i]]}"
}
### parallel-over-an-old-length ! cannot prove index is in bounds: `xs[i]` needs `xs.length >? i`
main = () => {
  let xs = [1 2 3]
  let n = xs.length
  loop k in [0..3) {
    printl"{[parallel i in [0..n) xs[i] + k]}"
    if xs.length >? 0 { xs.pop(); }
  }
}
'''

# compiler/lower_races.dewy: a closure made while a parallel body runs is that run's own, and so is
# its state; one it captured is shared. compiler/concurrency_waits.dewy: a local function given to a
# call is walked for waiting.
PROGRAMS += r'''
### parallel-own-closure-state = 3317 / [5 109 1213 3317 6421] / [[0 7 0] [1 7 1] [2 7 2]]
each = (xs:array<int64> f:((x:int64):>int64)):>int64 => {
  let t:int64 = 0
  loop x in xs { t = (t + f(x)) % 1000 }
  t
}
counted = (n:int64):>int => {
  let c:int64 = 0
  let next = ($capture c x:int64):>int64 => { c = (c + x) % 1000  c }
  let d:int64 = 0
  let add = ($capture @d x:int64) => { d = (d + x) % 1000 }
  loop i in [0..n) { add(i) }
  let again = () => { let twice = () => next(n)  twice() + twice() }
  each([1 2] @next) + again() + [1 n].map(@next)[1] + next(n) * 100 + d * 1000
}
main = () => {
  printl"{counted(3)}"
  printl"{[parallel i in [0..5) counted(i)]}"
  printl"{[parallel i in [0..3) {
    let xs = [i]
    let push = ($capture @xs x:int64) => { xs.push(x) }
    push(7)
    push(i)
    xs
  }]}"
}
### parallel-shared-closure-state-inner ! must not change 'c', a variable it captured
main = () => {
  let c:int64 = 0
  let next = ($capture c x:int64):>int64 => { c = (c + x) % 1000  c }
  printl"{[parallel i in [0..4) {let w = () => next(1)  w()}]}"
}
### parallel-shared-closure-state-given ! must not change 'c', a variable it captured
each = (xs:array<int64> f:((x:int64):>int64)):>int64 => { let t:int64 = 0  loop x in xs { t = (t + f(x)) % 1000 } t }
main = () => {
  let c:int64 = 0
  let next = ($capture c x:int64):>int64 => { c = (c + x) % 1000  c }
  printl"{[parallel i in [0..4) each([1 2] @next)]}"
}
### parallel-shared-closure-state-nested-parallel ! must not change 'c', a variable it captured
work = (n:int64):>int64 => {
  let c:int64 = 0
  let next = ($capture c x:int64):>int64 => { c = (c + x) % 1000  c }
  let ys = [parallel i in [0..4) next(1)]
  next(1);
  ys[0]
}
main = () => { printl"{[parallel i in [0..4) work(i)]}" }
### parallel-shared-closure-state-through-another ! must not change 'c', a variable it captured
main = () => {
  let c:int64 = 0
  let next = ($capture c x:int64):>int64 => { c = (c + x) % 1000  c }
  let w1 = () => { let w2 = () => next(1)  w2() }
  printl"{[parallel i in [0..4) w1()]}"
}
'''

# compiler/deadlock_channel_graph.dewy, deadlock_channel_walk.dewy, deadlock_channels.dewy: a wait
# that only a task still to be started could end never ends (a `parallel ( )` runs an item with
# or_throw in order, on its own task); a loop a break leaves sends less than it says.
PROGRAMS += r'''
### channel-peer-started-in-time = 10 3 0 / false
consume = (ch:Channel<int64>):>int => {
  let t:int = 0
  loop x in ch { t += x ?? 0 }
  t
}
feed = (ch:Channel<int64> n:int64):>void|Unsent<int64>|Canceled => {
  loop i in [0..n) { ch.send(i) or_throw }
  ch.close()
}
run = ():>void|Unsent<int64>|Canceled|Closed<int64> => {
  let a = channel<int64>(1)
  parallel (
    let first = consume(a)
    feed(a 5) or_throw
  )
  let b = channel<int64>(3)
  feed(b 3) or_throw
  concurrent { let second = spawn consume(b) }
  let c = channel<int64>(1)
  loop i in [0..5) { if i =? 1 {break}  c.send(i) or_throw }
  c.close()
  concurrent { let third = spawn consume(c) }
  let d = channel<int64>(1)
  loop i in [0..5) { if i =? 1 {break}  d.send(i) or_throw }
  printl"{first} {second} {third}"
}
main = () => { let r = run()  printl"{r is? Canceled}" }
### parallel-producer-first ! before it starts what would end that wait, the task spawned at line 16
produce = (ch:Channel<int64> n:int64):>void|Unsent<int64>|Canceled => {
  loop i in [0..n) { ch.send(i) or_throw }
  ch.close()
}
consume = (ch:Channel<int64>):>int => {
  let t:int = 0
  loop x in ch { t += x ?? 0 }
  printl"{t}"
  t
}
run = ():>void|Unsent<int64>|Canceled => {
  let ch = channel<int64>(1)
  parallel (
    produce(ch 5) or_throw
    consume(ch)
  )
}
main = () => { if run() is? Canceled {printl"canceled"}  }
### workers-after-sends ! before it starts what would end that wait, the task spawned at line 15
consume = (ch:Channel<int64>):>int => {
  let t:int = 0
  loop x in ch { t += x ?? 0 }
  t
}
feed = (ch:Channel<int64>):>void|Unsent<int64>|Canceled => {
  loop i in [0..5) { ch.send(i) or_throw }
  ch.close()
}
run = ():>void|Unsent<int64>|Canceled|Closed<int64> => {
  let ch = channel<int64>(4)
  loop i in [0..9) { ch.send(i) or_throw }
  ch.close()
  concurrent { loop w in [0..3) { spawn consume(ch) } }
}
main = () => { let r = run()  printl"{r is? Canceled}" }
### receive-before-sender ! before it starts what would end that wait, the task spawned at line 15
consume = (ch:Channel<int64>):>int => {
  let t:int = 0
  loop x in ch { t += x ?? 0 }
  t
}
feed = (ch:Channel<int64>):>void|Unsent<int64>|Canceled => {
  loop i in [0..5) { ch.send(i) or_throw }
  ch.close()
}
run = ():>void|Unsent<int64>|Canceled|Closed<int64> => {
  let ch = channel<int64>(1)
  parallel (
    let x = ch.receive or_throw
    feed(ch)
  )
  printl"{x}"
}
main = () => { let r = run()  printl"{r is? Canceled}" }
'''

# Two `??` of an optional known to hold an owner read one node, so the first moved the owner.
PROGRAMS += r'''
### optional-owner-defaults-twice = 5 5 5 / 0
$runtime_checks
let made:int64=0
let gone:int64=0
O=type of [id:int64
  $__drop__=():>void=>{gone += 1}
  $__copy__=():>O=>{made += 1 return O[id]}
  $__move__=():>O=>{return O[id]}
]
mk=(n:int64):>O=>{made += 1; O[n]}
show=(a:O b:O c:O):>void=>{printl"{a.id} {b.id} {c.id}"}
twice=(given:O?):>void=>{
  if given is? none {return}
  let first:O=(given ?? mk(7))
  let second:O=(given ?? mk(8))
  let third=if given is? O {given} else {mk(9)}
  show(first second third)
}
main=()=>{twice(mk(5)) printl"{made - gone}"}
'''

# Two copies of a value sharing a box compared equal without a look at a NaN or an `__eq__` in it,
# where the same value made twice did not.
PROGRAMS += r'''
### shared-boxes-are-compared-inside = false false false / true true false / false
$runtime_checks
Chain:type=[v:float64 next:Chain?]
Tag=type of [id:int64 next:Tag?]
__eq__=(a:Tag b:Tag):>bool=>false
main=()=>{
  let bad:float64=0.0/0.0
  let a=Chain[1.0 Chain[bad none]]
  let b=a
  printl"{a =? b} {a =? Chain[1.0 Chain[bad none]]} {a.next =? b.next}"
  let c=Chain[1.0 Chain[2.0 none]]
  let d=c
  printl"{c =? d} {c =? Chain[1.0 Chain[2.0 none]]} {c =? Chain[1.0 none]}"
  let u:array<Tag>=[Tag[1 Tag[2 none]]]
  let v=u
  printl"{u[0].next =? v[0].next}"
}
'''

# compiler/lower_generators.dewy: a loop that yields from an array of owners steps over each element's
# live byte
PROGRAMS += r'''
### lazy-loop-over-owners = 1 / 2 / 3 / 4 / 1 / 2 / 5 / 6 / 7 / 0
let made:int64=0
let gone:int64=0
O=type of [id:int64
  $__drop__=():>void=>{gone += 1}
  $__copy__=():>O=>{made += 1 return O[id]}
]
mk=(n:int64):>O=>{made += 1 O[n]}
each=(xs:array<O>):>generator<O> => lazy { loop x in xs {x} mk(4) }
spread=(xs:array<O>):>generator<O> => lazy { xs... mk(5) }
kept=(xs:array<O length=2>):>generator<O> => lazy { xs... }
go=():>void=>{
  loop v in each([mk(1) mk(2) mk(3)]) {printl(v.id)}
  loop v in spread([mk(1) mk(2)]) {printl(v.id)}
  loop v in kept([mk(6) mk(7)]) {printl(v.id)}
}
main=()=>{ go() printl"{made - gone}" }
'''

# compiler/lower_group.dewy: an owner a `lazy` body keeps across a yield can be given another value
# (it was an internal error)
PROGRAMS += r'''
### lazy-owner-replaced = 9 / 0 / 1 / 20 / 8 / 0 / 3 / -1 / 4 / 0
let made:int64=0
let gone:int64=0
O=type of [id:int64
  $__drop__=():>void=>{gone += 1}
  $__copy__=():>O=>{made += 1 return O[id]}
]
mk=(n:int64):>O=>{made += 1 O[n]}
Held=type of [a:O n:int64]
turns=(n:int64):>generator<O> => lazy {
  let v=mk(n)
  loop i in [0..3) { v v = mk(i) }
  let w=mk(20)
  [v w]=[w.copy() v.copy()]
  v
}
perhaps=(n:int64):>generator<int64> => lazy {
  let v:O?=mk(n)
  (if v is? O {v.id} else {-1})
  v = none
  (if v is? O {v.id} else {-1})
  let r=Held[mk(n) 1]
  r = Held[mk(4) 2]
  r.a.id
}
go=():>void=>{
  loop v in turns(9) {printl(v.id)}
  loop v in turns(8) {printl(v.id) if v.id =? 0 {break}}
  loop v in perhaps(3) {printl(v)}
}
main=()=>{ go() printl"{made - gone}" }
'''

# compiler/lower_generators.dewy: `loop @x in xs` with a yield in it goes over the elements where they
# are, without a copy of xs written over them
PROGRAMS += r'''
### lazy-loop-by-place = 13 / 18 / 13 / 19 / 0 / 13 / 19 / 4 / 4 / 4 / 4 / 0 / 4 / 4 / 0 / 3 / 3 / 3 / 0
let made:int64=0
let gone:int64=0
O=type of [id:int64
  $__drop__=():>void=>{gone += 1}
  $__copy__=():>O=>{made += 1 return O[id]}
]
mk=(n:int64):>O=>{made += 1 O[n]}
Held=type of [xs:array<O> n:int64]
marks=(n:int64):>generator<int64> => lazy {
  let r=Held[[mk(n) mk(8)] 1]
  let before=made
  loop @w in r.xs { w.id += 10 w.id }
  loop i in 0.. and @w in r.xs { w.id += i w.id }
  (if made =? before {0} else {1})
  loop w in r.xs {w.id}
  let rows:array<array<int64>>=[[n] [n n]]
  let old=rows
  loop @row in rows { loop @x in row { x += 1 x } row.push(0) }
  loop row in rows {row...}
  loop row in old {row...}
}
main=()=>{ loop v in marks(3) {printl(v)} printl"{made - gone}" }
'''

# compiler/lower_group.dewy: what a `loop @x in xs` may not do to xs is refused in a `lazy` body as
# well, where the program compiled and panicked
PROGRAMS += r'''
### lazy-loop-by-place-resized ! may add, remove or replace elements of names
names:array<string>=["a" "b"]
marked=():>generator<string> => lazy { loop @w in names { w w="{w}." } }
show=(items:generator<string>):>void=>{ loop item in items {printl(item) names.clear()} }
main=()=>{ show(marked()) }
'''

# compiler/lower_generators.dewy: `or_throw` inside an expression of a `lazy` body ends the generator
# there (it was refused as unsupported)
PROGRAMS += r'''
### lazy-or-throw-in-an-expression = from 1: 2 / from 1: 3 / 1 / 2 / end from 1 / no 9 / end from 7 / no 7 / from 2: 3 / 1 / 2 / end from 2 / no 9 / 0
let made:int64=0
let gone:int64=0
O=type of [id:int64
  $__drop__=():>void=>{gone += 1}
  $__copy__=():>O=>{made += 1 return O[id]}
]
Er=type of error & [m:string]
read=(n:int64):>O|Er=>{ if n >? 3 {return Er["no {n}"]} made += 1 O[n] }
sum=(xs:array<O>):>int64=>{ let s:int64<overflow='wrap'>=0 loop x in xs {s += x.id} s }
three=():>generator<int64> => lazy { loop i in [0..3) {i} }
sums=(n:int64):>generator<string|Er> => lazy {
  let w="from {n}"
  defer {printl"end {w}"}
  let k:int64<overflow='wrap'>=n
  loop (read(k) or_throw).id <? 3 {
    "{w}: {sum([read(k) or_throw read(1) or_throw])}"
    k += 1
  }
  loop q in three() { printl"{sum([read(1) or_throw read(if q >? 1 {9} else {q}) or_throw])}" }
}
show=(g:generator<string|Er>):>void=>{ loop v in g { match v {s:string=>printl(s) e:Er=>printl(e.m)} } }
main=()=>{ show(sums(1)) show(sums(7)) loop v in sums(2) { match v {s:string=>printl(s) e:Er=>printl(e.m)} } printl"{made - gone}" }
'''

# compiler/lower_generators.dewy: a loop over a generator inside a loop over the same generator, left
# by a return, drops what each of the two keeps and runs each one's defer with its own values
PROGRAMS += r'''
### generator-loops-nested-in-themselves = r1 [id=2 text="r2"] / r1 [id=2 text="r2"] / r1 [id=3 text="r3"] / done r2 2 / done r1 1 / 7 / done r4 4 / done r1 1 / no 4 / r1 [id=2 text="r2"] / r1 [id=2 text="r2"] / r1 [id=3 text="r3"] / done r2 2 / done r1 1 / 7 / done r4 4 / done r1 1 / no 4 / true
from p"@lib/core/rt.jo" import alloc_count
Row:type=[id:int64 text:string]
Er=type of error & [m:string]
row=(n:int64):>Row=>Row[n "r{n}"]
rows=(n:int64<n >=? 0 and n <? 100>):>generator<Row> => lazy { let w=row(n) defer {printl"done {w.text} {n}"} w loop i in [0..2) {row(n+i)} }
take=(n:int64):>Row|Er=>if n >? 3 {Er["no {n}"]} else {row(n)}
walk=():>int64|Er=>{
  loop a in rows(1) { loop b in rows(2) { printl"{a.text} {take(b.id) or_throw}" if b.id =? 3 {return 7} } }
  0
}
fail=():>int64|Er=>{ loop a in rows(1) { loop b in rows(4) { printl((take(b.id) or_throw).text) } } 0 }
go=():>void=>{ printl"{walk()}" let r=fail() if r is? Er {printl(r.m)} }
main=()=>{ go() let before=alloc_count() go() printl"{alloc_count() =? before}" }
'''

# compiler/checker_generators.dewy, compiler/effect_scan.dewy: a generator run inside its loop
# evaluates every argument once, in the order written, one its body never uses as well
PROGRAMS += r'''
### generator-arguments-in-order = arg 1 / arg 2 / arg 3 / 3 / 1 / arg 1 / arg 2 / arg 3 / arg 4 / arg 5 / 5 / 3 / 4 / 1 / 4 / b / 2 / arg 6 / arg 7 / 6 / 7
say=(n:int64):>int64=>{ printl"arg {n}" n }
pair=(a:int64 _b:int64 c:int64):>generator<int64> => lazy { loop _i in [0..1) {c a} }
join=(items:generator<int64> a:int64 b:int64):>generator<int64> => lazy { b loop x in items {x a} }
ends=(rows:array<string> last:string):>generator<string> => lazy { loop _i in [0..1) { last "{rows.length}" } }
main=()=>{
  loop y in pair(say(1) say(2) say(3)) {printl(y)}
  loop y in join(pair(say(1) say(2) say(3)) say(4) say(5)) {printl(y)}
  let rows=["a" "b"]
  loop y in ends(rows rows.pop()) {printl(y)}
  loop y in pair(c=say(6) _b=0 a=say(7)) {printl(y)}
}
'''

# compiler/lower_generators.dewy: the arguments of a loop over a generator that yields from itself are
# kept while it runs and dropped after it, in a release build as well
PROGRAMS += r'''
### generator-recursive-arguments = t0t1t2t0t3t0t1 t02 t12 t22 t02 / 3 2 / 3 1 / 2 / t0t1t2t0t3t0t1 t02 t12 t22 t02 / 3 2 / 3 1 / 2 / true
from p"@lib/core/rt.jo" import alloc_count
Tree:type=[id:int64 text:string left:Tree? right:Tree?]
walk=(t:Tree?):>generator<string> => lazy { if t is? Tree { walk(t.left)... t.text walk(t.right)... } }
runs=(xs:array<string> n:int64):>generator<string> => lazy { if n >? 0 { "{xs.length} {n}" runs(xs n - 1)... } }
grow=(n:int64<n >=? 0 and n <? 100>):>Tree=>Tree[n "t{n}" (if n >? 0 {grow(n - 1)} else {none}) (if n >? 1 {grow(n - 2)} else {none})]
let kept:Tree?=none
main=()=>{
  let before=alloc_count()
  loop _i in [0..2) {
    let out=""
    loop s in walk(grow(3)) {out="{out}{s}"}
    kept=grow(2)
    loop s in walk(kept) { kept=none let other=grow(2) out="{out} {s}{other.id}" }
    printl(out)
    let xs=["a" "b" "c"]
    loop s in runs(xs xs.pop().length + 1) {printl(s)}
    printl(xs.length)
  }
  printl"{alloc_count() =? before}"
}
'''

PARTS = re.split(r'^### (.*)$', PROGRAMS, flags=re.M)[1:]
CASES = {head.split()[0]: (head.split()[1], head.split(maxsplit=2)[2], source)
         for head, source in zip(PARTS[::2], PARTS[1::2])}
assert len(CASES) * 2 == len(PARTS)
BUILDS = {'default': ['build'], 'release': ['build', '--release'], 'checked': ['--internal-proof-check', 'build']}


@pytest.mark.parametrize('name', CASES)
def test_memory_rule(compiler, tmp_path, name):
    kind, expected, source = CASES[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    for mode, build in BUILDS.items():
        out = tmp_path / mode
        result = subprocess.run([str(compiler), *build, str(path), '-o', str(out)],
                                capture_output=True, text=True, timeout=patience(60))
        if kind == '!':
            assert result.returncode != 0 and expected in result.stderr, result.stderr
            return
        assert result.returncode == 0, result.stderr
        ran = subprocess.run([str(out)], capture_output=True, text=True, timeout=patience(20))
        assert (ran.returncode, ran.stdout.splitlines()) == (0, expected.split(' / ')), (mode, ran.stderr)


def test_unpacked_global_in_a_tick(compiler, tmp_path):
    """compiler/lower_determinism.dewy: a rolled-back tick that swaps two globals is warned of both."""
    path = tmp_path / 'tick.dewy'
    path.write_text('''import netplay
Pad:type = [dx:int64 = 0]
World:type = [n:int64 = 0]
let one:int64 = 1
let two:int64 = 2
step = (_world:World _pads:array<Pad>):>World => {
    [one two] = [two one]
    World[one]
}
main = () => {
    let left = netplay.session(World[] @step players=2 me=0)
    printl("{left.tick}")
}
''')
    result = subprocess.run([str(compiler), 'check', str(path)], capture_output=True, text=True, timeout=patience(60))
    assert result.returncode == 0, result.stderr
    assert "changes the global 'one'" in result.stderr and "changes the global 'two'" in result.stderr, result.stderr
